"""Environment bootstrap helper: copies .env.example to .env if missing."""

import secrets
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    env_example = ROOT / ".env.example"
    env_target = ROOT / ".env"

    if env_target.exists():
        print(f"[OK] {env_target} already exists — leaving unchanged.")
    elif env_example.exists():
        content = env_example.read_text(encoding="utf-8")
        content = content.replace(
            "SECRET_KEY=change-this-to-a-long-random-secret-key",
            f"SECRET_KEY={secrets.token_hex(32)}",
        )
        env_target.write_text(content, encoding="utf-8")
        print(f"[CREATED] {env_target} with a generated random SECRET_KEY.")
    else:
        print("[ERROR] .env.example not found.")

    (ROOT / "instance").mkdir(parents=True, exist_ok=True)
    print("[OK] Next steps:")
    print("  1. python scripts/initialise_database.py --seed-demo")
    print("  2. python scripts/create_admin.py")
    print("  3. python scripts/run_development.py")


if __name__ == "__main__":
    main()
