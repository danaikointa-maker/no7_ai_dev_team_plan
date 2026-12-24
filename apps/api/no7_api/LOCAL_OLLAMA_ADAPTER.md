# Local Ollama adapter — integration boundary

`local_ollama_adapter.generate_advice` is an internal, opt-in Python adapter, not
an API route or worker. It connects only to `127.0.0.1:11434` and pins the model
to `qwen3.5:4b`; HTTP proxies and redirects are not used. The local service and
its model must be trusted and configured to prevent cloud inference: loopback alone
does not prove that a service or tunnel stays offline. An inventory check is not
an attestation of the model or a guarantee against configuration changes.

The caller must authorize every request and select permitted data before calling
the adapter. It does not implement authentication, project RBAC, audit, secret
redaction, privacy classification, concurrent request limits, cancellation or
retention. Do not connect it to a user-facing route or real project data until
those controls and their acceptance tests are designed and reviewed. Its output is
untrusted advisory text; it cannot approve, queue, execute or deploy anything.

The existing U16 planner remains metadata-only. An opt-in project-scoped API now
calls this adapter after authentication and project authorization; it accepts
user-supplied text and optionally projects only finite structural plan fields.
The caller must confirm the input is appropriate. Automated filtering cannot
guarantee removal of secrets or source accidentally pasted into free text. Do not
send sensitive data. No worker, external provider, or automatic fallback is enabled.
The API requires `data_confirmed` to be the JSON boolean `true`; numeric `1`,
strings, `false`, null, and omitted confirmation are refused. Confirmation is not
proof of consent or a guarantee that the message contains no sensitive data.
The endpoint is disabled by default and has not passed real identity-provider or
target-host acceptance. A process-local lock limits inference to one request per
API process; it is not a distributed limit or a request-rate limit. An audit row
records each authorized attempted call before inference, without prompt or output;
an audit database failure refuses the call. Common credential-shaped strings are
refused, but detection is incomplete and is not a privacy guarantee. Do not use
real secrets or source in messages.

The loopback address is relative to the API process. In the current Compose
container it refers to that container, not an Ollama service on the host; the
existing Compose deployment therefore does not connect to host Ollama. Do not
expose Ollama or change container networking without a reviewed deployment design.
The lock is process-local; use only a single API process for a local pilot until
cross-process limits and abuse controls are in place. No inference outcome is
persisted in the audit record; the record means requested, not successful.