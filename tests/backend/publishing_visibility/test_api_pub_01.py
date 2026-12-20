"""Publishing visibility checks that do not need a database."""

from pathlib import Path


def test_publishing_package_does_not_request_certificates() -> None:
    root = (
        Path(__file__).resolve().parents[3]
        / "src"
        / "backend"
        / "app"
        / "modules"
        / "publishing"
    )
    source = "\n".join(path.read_text() for path in root.rglob("*.py"))
    assert "RequestCertificate" not in source
    assert "boto3" not in source
    assert "botocore" not in source
