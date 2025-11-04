# Schema

Common JSONL record (one segment/message per line):
```json
{"platform":"youtube|twitch",
 "channel":"string","doc_id":"string","type":"subtitle|chat|comment",
 "lang":"ko","ts":123.45,"user_hash":"hex|null",
 "text":"string",
 "meta":{"is_manual_sub":true,"emoji_ratio":0.12,"dup_score":0.08,"bucket":"talk"}}
```