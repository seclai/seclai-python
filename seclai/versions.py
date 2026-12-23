"""Dated API versions known to this release.

The API adds versions without an SDK release, so the server's set is always a
superset of this one — :meth:`Seclai.get_api_version` reports what it actually
supports. This list is nonetheless the client's **allowlist**, not a set of
convenience constants: :func:`validate_api_version` fails closed on anything
absent from it, because a newer version can reshape responses that this release
would then mis-decode rather than reject. To move ahead of the SDK, pass
``allow_unknown_api_version=True`` to the client.
"""

from __future__ import annotations

from enum import StrEnum


class ApiVersion(StrEnum):
    """A dated API version. Members are plain strings, so they can be passed
    anywhere ``api_version`` is accepted."""

    V2026_07_01 = "2026-07-01"
    V2026_07_27 = "2026-07-27"
    V2026_08_03 = "2026-08-03"
    V2026_08_21 = "2026-08-21"
    V2026_09_28 = "2026-09-28"
    V2026_09_30 = "2026-09-30"
    V2026_10_03 = "2026-10-03"
    V2026_10_05 = "2026-10-05"
    V2026_10_13 = "2026-10-13"
    V2026_10_16 = "2026-10-16"
    V2026_10_18 = "2026-10-18"
    V2026_10_19 = "2026-10-19"
    V2026_10_21 = "2026-10-21"
    V2026_10_28 = "2026-10-28"
    V2026_11_02 = "2026-11-02"
    V2026_11_04 = "2026-11-04"
    V2026_11_08 = "2026-11-08"
    V2026_11_09 = "2026-11-09"
    V2026_11_14 = "2026-11-14"
    V2026_11_19 = "2026-11-19"
    V2026_12_04 = "2026-12-04"
    V2026_12_05 = "2026-12-05"


#: Baseline applied to an unpinned, header-less caller.
DEFAULT_API_VERSION = ApiVersion.V2026_07_01

#: Newest version known to this SDK release. May lag the server.
LATEST_API_VERSION = ApiVersion.V2026_12_05


def validate_api_version(version: str | None, *, allow_unknown: bool) -> str | None:
    """Reject a version this release was not built against.

    A newer server version can change response shapes. Request-side mistakes
    surface as a 422, but a changed response just mis-decodes: renamed keys read
    as absent and reshaped payloads land as ``None``, silently. Opting into a
    version the SDK has never seen therefore fails closed unless asked otherwise.

    This guards the header only. An account pinned server-side can still be newer
    than this release — read :meth:`Seclai.get_api_version` and compare
    ``effective_version`` against :data:`LATEST_API_VERSION` to detect that.
    """
    if version is None or allow_unknown:
        return version
    known = [v.value for v in ApiVersion]
    if version not in known:
        raise ValueError(
            f"Unknown api_version {version!r}. This release was built against "
            f"{', '.join(known)}. A newer API version can change response shapes, "
            "which this client would decode incorrectly rather than reject. "
            "Upgrade the SDK, or pass allow_unknown_api_version=True to proceed "
            "anyway."
        )
    return version
