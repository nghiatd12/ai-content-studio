"""Path traversal hardening for creative asset uploads (asset_role -> filename)."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image

from app.services.creative_asset_service import (
    ALLOWED_ASSET_ROLES,
    normalize_asset_role,
    resolve_path_inside,
)

TRAVERSAL_ROLES = [
    "../../../evil",
    "..\\..\\..\\evil",
    "CHARACTER/../../evil",
    "CHARACTER\\..\\..\\evil",
    "/etc/passwd",
    "C:\\Windows\\System32\\evil",
    "C:evil",
    "\\\\server\\share\\evil",
    "//server/share/evil",
    "..",
    ".",
    "",
    "   ",
    "CHARACTER\x00",
    "CHAR:ACTER",
    "%2e%2e%2fevil",
    "CHARACTER_SHEET/x",
]

BAD_FILENAMES_POSIX = ["../x.png", "a/b.png", "/abs.png", "..", ".", "", "x\x00.png"]
BAD_FILENAMES_WINDOWS = [
    "..\\x.png",
    "a\\b.png",
    "C:\\x.png",
    "C:x.png",
    "\\\\srv\\share\\x.png",
    "\\x.png",
    "x.png:stream",
]


def _png_bytes() -> bytes:
    buf = BytesIO()
    Image.new("RGBA", (64, 64), (10, 20, 30, 255)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.mark.parametrize("role", sorted(ALLOWED_ASSET_ROLES))
def test_allowlisted_roles_are_accepted_case_insensitively(role: str) -> None:
    assert normalize_asset_role(role) == role
    assert normalize_asset_role(f"  {role.lower()} ") == role


@pytest.mark.parametrize("role", TRAVERSAL_ROLES)
def test_traversal_and_unknown_roles_are_rejected(role: str) -> None:
    with pytest.raises(HTTPException) as err:
        normalize_asset_role(role)
    assert err.value.status_code == 400


def test_none_role_is_rejected() -> None:
    with pytest.raises(HTTPException):
        normalize_asset_role(None)


@pytest.mark.parametrize("name", BAD_FILENAMES_POSIX + BAD_FILENAMES_WINDOWS)
def test_resolve_path_inside_rejects_posix_and_windows_escapes(tmp_path: Path, name: str) -> None:
    root = tmp_path / "storage"
    base = root / "projects" / "p1" / "images" / "creative_assets"
    base.mkdir(parents=True)
    with pytest.raises(HTTPException) as err:
        resolve_path_inside(base, name, root)
    assert err.value.status_code == 400


def test_resolve_path_inside_rejects_base_outside_storage_root(tmp_path: Path) -> None:
    root = tmp_path / "storage"
    root.mkdir()
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    with pytest.raises(HTTPException):
        resolve_path_inside(outside, "character_abc.png", root)


def test_resolve_path_inside_accepts_plain_filename(tmp_path: Path) -> None:
    root = tmp_path / "storage"
    base = root / "projects" / "p1" / "images" / "creative_assets"
    base.mkdir(parents=True)
    out = resolve_path_inside(base, "character_0123456789.png", root)
    assert out.parent == base.resolve()
    assert out.is_relative_to(root.resolve())


def _new_project(client: TestClient) -> str:
    res = client.post("/api/v1/projects", json={"title": "Security path test", "topic": "Kiểm tra bảo mật"})
    assert res.status_code in (200, 201), res.text
    return res.json()["id"]


@pytest.mark.parametrize("role", ["../../../evil", "..\\..\\..\\evil", "C:\\evil", "/tmp/evil"])
def test_import_endpoint_rejects_traversal_role_and_writes_nothing(
    client: TestClient, tmp_path: Path, role: str
) -> None:
    project_id = _new_project(client)
    before = {p for p in tmp_path.rglob("*") if p.is_file()}
    res = client.post(
        f"/api/v1/creative-assets/projects/{project_id}/import",
        files={"file": ("x.png", _png_bytes(), "image/png")},
        data={"asset_role": role, "asset_origin": "USER_UPLOAD", "provider": "google_ai_studio_manual"},
    )
    assert res.status_code == 400, res.text
    after = {p for p in tmp_path.rglob("*") if p.is_file() and p.suffix == ".png"}
    assert after <= before
    assert not list(tmp_path.parent.glob("evil*"))


def test_import_endpoint_valid_upload_still_works(client: TestClient) -> None:
    project_id = _new_project(client)
    res = client.post(
        f"/api/v1/creative-assets/projects/{project_id}/import",
        files={"file": ("ok.png", _png_bytes(), "image/png")},
        data={"asset_role": "character", "asset_origin": "USER_UPLOAD", "provider": "google_ai_studio_manual"},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["asset_role"] == "CHARACTER"
