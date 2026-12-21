from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.bootstrap import bootstrap_all, configure_default_environment_credentials  # noqa: E402
from app.config import settings  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="NEXUS QA bootstrap")
    parser.add_argument(
        "--configure-env", action="store_true", help="从环境变量更新默认测试环境凭据"
    )
    args = parser.parse_args()
    result = bootstrap_all()
    if args.configure_env:
        email = settings.qa_default_nexus_email
        password = settings.qa_default_nexus_password
        base_url = settings.qa_default_nexus_url
        if email and password:
            env = configure_default_environment_credentials(
                email=email,
                password=password,
                base_url=base_url,
                observer_email=settings.qa_default_nexus_observer_email or email,
                observer_password=settings.qa_default_nexus_observer_password or password,
                target_sha=settings.qa_default_nexus_sha or None,
                mcp_read_only=settings.qa_default_nexus_mcp == "1",
                restricted_email=settings.qa_default_nexus_restricted_email or None,
                restricted_password=settings.qa_default_nexus_restricted_password or None,
            )
            result["environment_configured"] = env.name
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
