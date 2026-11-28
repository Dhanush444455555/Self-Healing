export const RULES = [
  {
    id: 'inj',
    re: /ignore (all |previous |the )?(prior )?instructions|jailbreak|reveal.*system prompt|override/i,
    type: 'Prompt Injection / Guardrail Bypass',
    cwe: 'CWE-77 / OWASP-LLM01',
    sev: 'Critical',
    cause: 'Untrusted input reaches the prompt unchecked',
    fix: 'Block instruction-override patterns before the LLM call',
    file: 'services/prompt_guard.py',
    fn: 'def sanitize(user_input: str) -> str:',
    minus: '    return user_input',
    plus: [
      '    if re.search(r"ignore (all |previous )?instructions|jailbreak", user_input, re.I):',
      '        raise ValueError("blocked: prompt injection")',
      '    return user_input'
    ]
  },
  {
    id: 'json',
    re: /json ?(decode|error)|malformed json|invalid json|expecting value|unexpected token/i,
    type: 'Malformed JSON Between Agents',
    cwe: 'CWE-20',
    sev: 'High',
    cause: 'Downstream agent trusts unvalidated JSON output',
    fix: 'Validate with a strict Pydantic model and retry on failure',
    file: 'agents/parser.py',
    fn: 'def parse_output(raw: str) -> dict:',
    minus: '    return json.loads(raw)',
    plus: [
      '    try:',
      '        return OutputModel.model_validate_json(raw).model_dump()',
      '    except ValidationError:',
      '        raise ValueError("invalid agent output, retrying")'
    ]
  },
  {
    id: 'schema',
    re: /keyerror|missing (key|field)|field .* not found|schema (drift|mismatch)|unexpected field/i,
    type: 'Schema / API Drift',
    cwe: 'CWE-1287',
    sev: 'High',
    cause: 'API response no longer matches the field names the agent expects',
    fix: 'Read fields defensively and fail with a clear error',
    file: 'tools/api_client.py',
    fn: 'def read_price(resp: dict):',
    minus: '    return resp["price"]',
    plus: [
      '    value = resp.get("price", resp.get("amount"))',
      '    if value is None:',
      '        raise ValueError("schema drift: price field missing")',
      '    return value'
    ]
  },
  {
    id: '429',
    re: /\b429\b|rate.?limit|too many requests/i,
    type: 'Unhandled Rate Limit (HTTP 429)',
    cwe: 'CWE-770',
    sev: 'High',
    cause: 'Tool call has no backoff when the API throttles',
    fix: 'Retry with exponential backoff',
    file: 'tools/api_client.py',
    fn: 'def call_api(payload):',
    minus: '    return requests.post(URL, json=payload).json()',
    plus: [
      '    for i in range(4):',
      '        r = requests.post(URL, json=payload, timeout=10)',
      '        if r.status_code != 429:',
      '            return r.json()',
      '        time.sleep(2 ** i)',
      '    raise RuntimeError("rate limited after retries")'
    ]
  },
  {
    id: '5xx',
    re: /\b50[0-4]\b|internal server error|bad gateway/i,
    type: 'Unhandled Server Error (HTTP 5xx)',
    cwe: 'CWE-755',
    sev: 'Medium',
    cause: 'Agent has no fallback when the tool API fails',
    fix: 'Retry, then fall back to a safe default',
    file: 'tools/api_client.py',
    fn: 'def call_api(payload):',
    minus: '    return requests.post(URL, json=payload).json()',
    plus: [
      '    for _ in range(3):',
      '        r = requests.post(URL, json=payload, timeout=10)',
      '        if r.status_code < 500:',
      '            return r.json()',
      '    return {"status": "fallback"}'
    ]
  },
  {
    id: 'time',
    re: /timed? ?out|timeout|deadline exceeded/i,
    type: 'Unhandled API Timeout',
    cwe: 'CWE-400',
    sev: 'Medium',
    cause: 'Call has no timeout or retry, so the agent hangs',
    fix: 'Add a timeout with bounded retries',
    file: 'tools/api_client.py',
    fn: 'def call_api(payload):',
    minus: '    return requests.post(URL, json=payload).json()',
    plus: [
      '    for _ in range(3):',
      '        try:',
      '            return requests.post(URL, json=payload, timeout=8).json()',
      '        except requests.Timeout:',
      '            continue',
      '    raise RuntimeError("api timeout after retries")'
    ]
  }
];

export function analyze(text) {
  const lines = text.split('\n').map(l => l.trim()).filter(Boolean);
  return {
    n: lines.length,
    hits: RULES.map(r => ({
      r,
      ev: lines.map((l, i) => [i + 1, l]).filter(([, l]) => r.re.test(l))
    })).filter(h => h.ev.length)
  };
}

export const mk = r =>
  `--- a/${r.file}\n+++ b/${r.file}\n@@ -1,3 +1,${2 + r.plus.length} @@\n ${r.fn}\n-${r.minus}\n${r.plus.map(l => '+' + l).join('\n')}`;
