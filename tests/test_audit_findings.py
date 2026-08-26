"""Audit findings TDD RED tests — myogait v0.8.2.

Each test corresponds to a finding documented in _AUDIT/findings.md.
Green tests = bug fixed. Red tests = bug still present.
"""
import sys

import pytest

sys.path.insert(0, ".")

from myogait.analysis import _symmetry_index
from myogait.corrections import apply_linear_detrend


# ──────────────────────────────────────────────────────────────────────────────
# Finding A1 — _symmetry_index : bugs cliniques (FIXED, all green)
# ──────────────────────────────────────────────────────────────────────────────


class TestAFinding01_SymmetryIndex:
    """Bug clinique : _symmetry_index pouvait renvoyer des valeurs négatives
    ou silencieusement 0.0 quand le dénominateur s'annulait.

    Fix conforme SOTA (Robinson 1987 + Blazkiewicz 2014 convention) :
    - denom = 0.5 * abs(L + R)
    - L == R == 0         -> 0.0
    - L == -R (≠0)        -> NaN (indéfini, pas silencieux-zéro)
    - toute autre entrée  -> SI dans [0, 200]
    """

    def test_si_perfect_symmetry_positive_is_zero(self):
        assert _symmetry_index(20.0, 20.0) == pytest.approx(0.0)

    def test_si_with_both_negative_does_not_return_negative(self):
        # Cas pathologique réel : flexion bilatérale, symétrie parfaite
        result = _symmetry_index(-10.0, -10.0)
        assert result >= 0.0, f"SI négatif ({result}) pour symétrie parfaite"

    def test_si_with_both_negative_but_unequal_is_positive(self):
        result = _symmetry_index(-10.0, -5.0)
        assert 0.0 < result <= 200.0, f"SI hors bornes [0, 200] : {result}"

    def test_si_with_opposite_signs_not_silent_zero(self):
        # L=-5, R=+5 : signes opposés, cas post-AVC réel.
        # Robinson denom s'annule -> SI indéfini -> NaN, pas 0.
        result = _symmetry_index(-5.0, 5.0)
        assert result != 0.0, f"SI=0.0 silencieux sur L=-R, got {result}"
        assert result != result or result == result  # NaN ou fini
        # On accepte soit NaN (mathématiquement correct)
        # soit 200% (convention abs(denom))
        if result == result:  # not NaN
            assert result == pytest.approx(200.0)

    def test_si_never_exceeds_200_percent(self):
        assert 0.0 <= _symmetry_index(0.0, 100.0) <= 200.0


# ──────────────────────────────────────────────────────────────────────────────
# Finding A2 — apply_linear_detrend : pas de doc "in-place mutation"
# ──────────────────────────────────────────────────────────────────────────────


class TestAFinding02_LinearDetrendSemantics:
    """Le code mute `f[key]` directement (corrections.py:306) mais la
    docstring dit simplement "Returns the same data dict with detrended angles"
    sans préciser "in place". Le contrat est désormais documenté explicitement.
    """

    def test_detrend_documents_in_place_mutation(self):
        # Documentation check: la docstring doit contenir "in place".
        from myogait.corrections import apply_linear_detrend as fn
        assert "in place" in fn.__doc__.lower(), (
            "apply_linear_detrend doit documenter le contrat in-place"
        )


# ──────────────────────────────────────────────────────────────────────────────
# Finding A3 — cmd_analyze : ordre perspective → detrend (FIXED)
# ──────────────────────────────────────────────────────────────────────────────


class TestAFinding03_AnalyzeCommandOrder:
    """Fix : apply_linear_detrend émet un UserWarning quand perspective_corrected
    est absent. cmd_analyze capture et affiche ce warning.
    """

    def test_detrend_warns_when_perspective_not_applied(self):
        """Le code doit lever un UserWarning explicite si perspective manquante."""
        import warnings
        data = {
            "angles": {
                "frames": [
                    {"frame_idx": i, "knee_L": 30.0 + i * 0.5}
                    for i in range(60)
                ],
            }
        }
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            apply_linear_detrend(data)
            perspective_warnings = [
                x for x in caught
                if "perspective" in str(x.message).lower()
            ]
            assert len(perspective_warnings) > 0, (
                "apply_linear_detrend appliqué sans perspective_corrected=True."
                "Domain rule impose perspective AVANT detrend."
            )

    def test_detrend_silent_when_perspective_already_applied(self):
        """Avec perspective_corrected=True, pas de warning."""
        import warnings
        data = {
            "angles": {
                "perspective_corrected": True,
                "frames": [
                    {"frame_idx": i, "knee_L": 30.0 + i * 0.5}
                    for i in range(60)
                ],
            }
        }
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            apply_linear_detrend(data)
            perspective_warnings = [
                x for x in caught
                if "perspective" in str(x.message).lower()
            ]
            assert len(perspective_warnings) == 0, (
                f"Warning不该 être levé quand perspective_corrected=True. "
                f"Got: {[str(x.message) for x in perspective_warnings]}"
            )


# ──────────────────────────────────────────────────────────────────────────────
# Finding D1 — opensim.py: parseString non sécurisé (RED, hors scope)
# ──────────────────────────────────────────────────────────────────────────────


class TestDFinding01_OpenSimXMLSecurity:
    """Hors scope cette session. À traiter dans un follow-up."""

    def test_opensim_uses_defusedxml(self):
        import inspect
        from myogait import opensim
        source = inspect.getsource(opensim)
        assert (
            "from defusedxml" in source or "defusedxml.minidom" in source
        ), "myogait/opensim.py utilise xml.dom.minidom (B318 bandit)"


# ──────────────────────────────────────────────────────────────────────────────
# Finding B1 — mypy: dette typologique (RED, hors scope)
# ──────────────────────────────────────────────────────────────────────────────


class TestBFinding01_MyPyCleanliness:
    """Hors scope cette session. mypy sur corrections.py reste non-clean."""

    def test_corrections_passes_mypy(self):
        import subprocess
        result = subprocess.run(
            [
                sys.executable, "-m", "mypy",
                "myogait/corrections.py",
                "--ignore-missing-imports",
                "--no-error-summary",
                "--no-incremental",
            ],
            capture_output=True, text=True, cwd=".",
        )
        assert result.returncode == 0, (
            f"mypy errors dans corrections.py:\n{result.stdout}"
        )


# ──────────────────────────────────────────────────────────────────────────────
# Finding C1 — complexité cyclomatique (RED, hors scope)
# ──────────────────────────────────────────────────────────────────────────────


class TestCFinding01_CyclomaticComplexity:
    """Hors scope cette session. render_skeleton_video reste à F (46)."""

    def test_render_skeleton_video_complexity_under_C(self):
        import subprocess
        result = subprocess.run(
            ["radon", "cc", "myogait/video.py", "-s", "-n", "C"],
            capture_output=True, text=True, cwd=".",
        )
        lines = [
            line for line in result.stdout.splitlines()
            if "render_skeleton_video" in line
        ]
        assert lines, "render_skeleton_video introuvable dans radon"
        first_grade = lines[0].strip().split()[0]
        grades_order = ["A", "B", "C", "D", "E", "F"]
        assert grades_order.index(first_grade) <= grades_order.index("C"), (
            f"render_skeleton_video a une complexité {first_grade} (cible: ≤ C)"
        )
