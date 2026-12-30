"""Shared canonical-id helpers for the correction pages."""

from collections.abc import Callable
from typing import cast

from ..importing import canonical_id as _canonical_id
from ..importing import identity_key as _identity_key

canonical_id = cast(Callable[[str | None], str], _canonical_id)
identity_key = cast(Callable[[str | None], str], _identity_key)
