---
description: WhatsApp digest on demand, e.g. "/digest family 48" or "/digest all 24"
---
Make a WhatsApp digest. Arguments: $ARGUMENTS (first: a category key from categories.json or "all"; second: hours, default 24).

1. Run `python3 digest/export.py data/wa.db categories.json data/digests/now --hours <hours>`.
   If it prints UNMAPPED lines, list them at the end and ask which category they belong to.
2. Read `prompts/digest.md` and follow it for each requested category, reading `data/digests/now/<category>.txt`.
3. Answer here in the chat, one block per category. Never send anything to WhatsApp: this project only reads.
