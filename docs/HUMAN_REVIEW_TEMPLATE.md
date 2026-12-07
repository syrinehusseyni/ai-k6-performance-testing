# Generated k6 script review record

Copy this file to `ai/evaluation/reviews/<run-id>.md` for each candidate considered for a full run.

## Candidate identity

- Run ID:
- Candidate path:
- Profile:
- Plan/prompt-log entry:
- Git commit:
- Reviewer:
- Review date (UTC):
- Candidate SHA-256:

## Review checklist

- [ ] All paths and HTTP methods match the current OpenAPI specification.
- [ ] Requests use valid, known test data.
- [ ] No unintended POST, PUT, PATCH, or DELETE traffic.
- [ ] VU stages and duration match the intended profile and safe limits.
- [ ] Thresholds have units and are justified as experiment targets.
- [ ] Checks verify expected response behavior.
- [ ] Validation output and any repair history were inspected.
- [ ] Candidate is safe to execute against the selected environment.

## Decision

- Decision: pending / approved / changes requested / rejected
- Active review time (minutes):
- Findings and requested changes:
- Final frozen script path (if approved):
- Frozen script SHA-256 (if approved):
- Reviewer notes:

Approval applies to the exact candidate hash above. Any script change requires a new review record.
