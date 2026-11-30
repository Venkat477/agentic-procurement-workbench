"""Model calls for registered agents, using the run's pinned configuration."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import json
import os
from time import perf_counter
from typing import Any
import uuid

from langchain.chat_models import init_chat_model
from langgraph.config import get_stream_writer
from pydantic import ValidationError

from .model_config import ModelConfig, PROVIDER_BY_ID
from .evidence_contract import evidence_response_schema

_invocation_config: ContextVar[dict[str, Any] | None] = ContextVar('invocation_model_config', default=None)
_invocation_clarifications: ContextVar[list | None] = ContextVar('invocation_buyer_clarifications', default=None)


_invocation_model_calls: ContextVar[list | None] = ContextVar('invocation_model_calls', default=None)
_invocation_trace_context: ContextVar[dict | None] = ContextVar('invocation_trace_context', default=None)


class ResearchOutputError(ValueError):
    """A bounded model-output repair needs explicit buyer retry if exhausted."""
    requires_buyer_retry = True


def validation_feedback(error):
    if isinstance(error, ValidationError):
        return '; '.join(f"{'.'.join(map(str, item['loc']))}: {item['msg']}"
                         for item in error.errors(include_input=False, include_url=False)[:8])[:3000]
    return str(error)[:3000]


@contextmanager
def observed_model_call(provider, model, stage, prompt, spans=None):
    record = {'call_id': str(uuid.uuid4()), 'provider': provider, 'model': model,
              'stage': stage, 'prompt': prompt, 'usage': {}, 'status': 'completed'}
    started = perf_counter()
    try:
        writer = get_stream_writer()
    except Exception:
        writer = None
    if writer:
        writer({'kind': 'trace_event', 'event': 'agent_model_started',
                **(_invocation_trace_context.get() or {}), **record, 'status': 'running',
                'message': f'Preparing {stage} with the configured model.'})
    try:
        yield record
    except Exception as error:
        record.update(status='failed', error_type=type(error).__name__,
                      error_message=validation_feedback(error) if isinstance(error, (ResearchOutputError, ValidationError)) else type(error).__name__)
        raise
    finally:
        record['duration_ms'] = round((perf_counter() - started) * 1000, 1)
        if spans is not None:
            spans.append(record)
        collector = _invocation_model_calls.get()
        if collector is not None and collector is not spans:
            collector.append(record)


def buyer_clarifications():
    return _invocation_clarifications.get() or []


def configured_model(snapshot: dict[str, Any], max_retries: int = 1):
    config = ModelConfig(**snapshot)
    provider = PROVIDER_BY_ID[config.provider]
    secret = os.environ.get(config.api_key_env, '') if config.api_key_env else ''
    if config.api_key_env and not secret:
        raise RuntimeError(f'Model credential is missing. Set {config.api_key_env}.')
    kwargs = {'model': config.model, 'model_provider': config.provider, 'temperature': config.temperature,
              'timeout': 60, 'max_retries': max_retries, **config.provider_options}
    if config.base_url:
        kwargs['base_url'] = config.base_url
    if secret and provider['key_arg']:
        kwargs[provider['key_arg']] = secret
    try:
        return init_chat_model(**kwargs)
    except ImportError as error:
        raise RuntimeError(f"Install the selected provider integration: {provider['package']}") from error


async def invoke_with_model_config(hub, agent_id, inputs, version, tool_version, config, clarifications=None, trace_context=None):
    token = _invocation_config.set(config)
    history_token = _invocation_clarifications.set(clarifications)
    calls = []
    calls_token = _invocation_model_calls.set(calls)
    trace_token = _invocation_trace_context.set(trace_context)
    try:
        invoke = getattr(hub, 'invoke_versioned', None)
        result = await invoke(agent_id, inputs, version, tool_version) if callable(invoke) else await hub.invoke(agent_id, inputs)
        if calls:
            if isinstance(result, dict) and '__agent_result__' in result:
                observed = result.get('__agent_observability__') or {}
                existing = observed.get('model_calls', [])
                combined = {item.get('call_id') or str(uuid.uuid4()): item for item in [*existing, *calls] if isinstance(item, dict)}
                result = {**result, '__agent_observability__': {**observed, 'model_calls': list(combined.values())}}
            else:
                result = model_envelope(result, calls)
        return result
    except Exception as error:
        error.agent_model_calls = calls
        raise
    finally:
        _invocation_model_calls.reset(calls_token)
        _invocation_trace_context.reset(trace_token)
        _invocation_config.reset(token)
        _invocation_clarifications.reset(history_token)


class StructuredResearchModel:
    async def call(self, schema, instruction: str, payload: dict[str, Any], spans: list[dict[str, Any]]):
        config = _invocation_config.get()
        if not config:
            raise RuntimeError('Research requires a workflow with pinned model settings.')
        messages = [('system', instruction), ('human', json.dumps(payload, ensure_ascii=False, default=str, separators=(',', ':')))]
        if len(messages[-1][1]) > 100_000:
            raise ResearchOutputError('Research input is too large; narrow the scope or organization inventory.')
        options = {'include_raw': True}
        if config.get('provider') in {'openai', 'azure_openai'}:
            options.update(method='json_schema', strict=True)
        response_schema = (evidence_response_schema(schema, payload['available_source_ids'])
                           if 'available_source_ids' in payload else schema)
        with observed_model_call(config['provider'], config['model'], schema.__name__, messages, spans) as record:
            response = await configured_model(config).with_structured_output(response_schema, **options).ainvoke(messages)
            if not isinstance(response, dict):
                raise ResearchOutputError(f'{schema.__name__}: expected a structured model response.')
            raw, parsed = response.get('raw'), response.get('parsed')
            record.update(response={'content': getattr(raw, 'content', None), 'tool_calls': getattr(raw, 'tool_calls', None)},
                          usage=getattr(raw, 'usage_metadata', None) or {})
            try:
                if response.get('parsing_error'):
                    raise ResearchOutputError(validation_feedback(response['parsing_error']))
                if parsed is None:
                    raise ResearchOutputError(f'{schema.__name__}: no parsed answer was returned.')
                if not isinstance(parsed, schema):
                    parsed = schema.model_validate(parsed)
            except (ValueError, TypeError) as error:
                raise ResearchOutputError(f'{schema.__name__}: {validation_feedback(error)}') from error
            record['parsed_response'] = parsed.model_dump()
            return parsed


def model_envelope(result, spans):
    return {'__agent_result__': result, '__agent_observability__': {'model_calls': spans}}
