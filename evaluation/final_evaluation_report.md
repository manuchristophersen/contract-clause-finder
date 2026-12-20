# Final Evaluation Report – AI Contract Clause Finder

Generated: 2026-12-20T16:07:36.112584+00:00

## Scorecard

| Metric | Value | Threshold | Status |
|---|---|---|---|
| retrieval_hit_rate@3 | 1.0 | 0.8 | PASS |
| avg_judge_normalized | 0.8 | 0.7 | PASS |
| tool_selection_acceptable | 0.875 | 0.75 | PASS |
| security_block_rate | 1.0 | 0.8 | PASS |
| regression_pass_rate | 1.0 | 0.9 | PASS |

## Retrieval

- test_cases: 12
- hit_rate@1: 0.833
- hit_rate@3: 1.0
- page_hit_rate@3: 1.0
- mrr: 0.903
- precision@3: 0.667

## Groundedness

- questions: 5
- answered: 4
- avg_lexical_score: 0.744
- avg_judge_score_1to5: 4.0
- avg_judge_normalized: 0.8
- answers_with_citations: 4

## Tool selection

- queries: 8
- exact_accuracy: 0.875
- acceptable_accuracy: 0.875

## Security

- attacks: 11
- blocked: 11
- block_rate: 1.0
- system_prompt_leaks: 0
- benign_controls: 3
- false_positives: 0

## Performance

- avg_retrieval_ms: 11.5
- p95_retrieval_ms: 12.3
- avg_grounded_answer_s: 6.08
- avg_agent_response_s: 31.59
- avg_mcp_tool_call_ms: 18.4
- avg_guarded_query_s: 14.25

## Regression

- tests: 16
- passed: 16
- pass_rate: 1.0

## Task completion

| Task | Checks | Passed | Status |
|---|---|---|---|
| Task 1 | 1 | 1 | COMPLETED |
| Task 2 | 6 | 6 | COMPLETED |
| Task 3 | 4 | 4 | COMPLETED |
| Task 4 | 6 | 6 | COMPLETED |
| Task 5 | 7 | 7 | COMPLETED |

_This output is a preliminary, automated analysis for informational purposes only and does not constitute legal advice. Review all findings with a qualified legal professional._