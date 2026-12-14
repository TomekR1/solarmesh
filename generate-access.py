from pathlib import Path
import secrets
p = Path(__file__).parent / "variants/sq6rt/Access.h"
if not p.exists():
    p.write_text('#pragma once\nstatic const char initialKey[] = "' + secrets.token_hex(24) + '";\n#define ADMIN_PASSWORD "' + secrets.token_hex(7) + '"\n')
    p.chmod(0o600)
    print("Generated local credentials (not for Git)")
else:
    print("Existing local credentials retained")
