"""Subprocess test verifying lazy imports do not pull in heavy dependencies."""

from __future__ import annotations

import os
import subprocess
import sys

FORBIDDEN_MODULES = ("seleniumbase", "google", "google.genai", "PIL", "httpx")


def test_import_and_construct_verifier_load_no_heavy_deps() -> None:
    code = (
        "import sys\n"
        "import stealth_verify\n"
        "import stealth_verify.core.orchestrator\n"
        "verifier = stealth_verify.StealthVerifier()\n"
        f"forbidden = {FORBIDDEN_MODULES!r}\n"
        "loaded = [name for name in forbidden if name in sys.modules]\n"
        "assert not loaded, f'Unexpected heavy imports loaded: {loaded}'\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", code],
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, (
        f"Subprocess failed:\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
    )


def test_import_adapter_and_session_load_no_heavy_deps() -> None:
    code = (
        "import sys\n"
        "import stealth_verify.adapters.seleniumbase.session\n"
        "import stealth_verify.adapters.seleniumbase.adapter\n"
        f"forbidden = {FORBIDDEN_MODULES!r}\n"
        "loaded = [name for name in forbidden if name in sys.modules]\n"
        "assert not loaded, f'Unexpected heavy imports loaded: {loaded}'\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", code],
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, (
        f"Subprocess failed:\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
    )


def test_import_and_construct_gemini_provider_load_no_heavy_deps() -> None:
    code = (
        "import sys\n"
        "from pydantic import SecretStr\n"
        "import stealth_verify.providers.gemini_vision as gv\n"
        "provider = gv.GeminiVisionProvider(\n"
        "    SecretStr('dummy-not-a-key'), 'test-model'\n"
        ")\n"
        "assert 'dummy-not-a-key' not in repr(provider)\n"
        f"forbidden = {FORBIDDEN_MODULES!r}\n"
        "loaded = [name for name in forbidden if name in sys.modules]\n"
        "assert not loaded, f'Unexpected heavy imports loaded: {loaded}'\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", code],
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, (
        f"Subprocess failed:\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
    )


def test_construct_verifier_with_gemini_settings_and_plugins_load_no_heavy_deps() -> (
    None
):
    code = (
        "import sys\n"
        "import stealth_verify.plugins\n"
        "from stealth_verify import Settings, StealthVerifier\n"
        "verifier = StealthVerifier(\n"
        "    Settings(\n"
        "        gemini_api_key='dummy-not-a-key',\n"
        "        vision_model_primary='test-model',\n"
        "    )\n"
        ")\n"
        "assert verifier is not None\n"
        f"forbidden = {FORBIDDEN_MODULES!r}\n"
        "loaded = [name for name in forbidden if name in sys.modules]\n"
        "assert not loaded, f'Unexpected heavy imports loaded: {loaded}'\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", code],
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, (
        f"Subprocess failed:\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
    )


def test_import_slider_plugin_loads_no_cv_or_heavy_deps() -> None:
    forbidden = (*FORBIDDEN_MODULES, "cv2", "numpy")
    code = (
        "import sys\n"
        "import stealth_verify\n"
        "import stealth_verify.plugins.slider as slider_mod\n"
        "plugin = slider_mod.SliderPlugin()\n"
        "assert plugin.name == 'slider'\n"
        f"forbidden = {forbidden!r}\n"
        "loaded = [name for name in forbidden if name in sys.modules]\n"
        "assert not loaded, f'Unexpected heavy imports loaded: {loaded}'\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", code],
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, (
        f"Subprocess failed:\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
    )


def test_import_audio_modules_load_no_stt_or_heavy_deps() -> None:
    forbidden = (
        *FORBIDDEN_MODULES,
        "torch",
        "whisper",
        "faster_whisper",
        "speech_recognition",
    )
    code = (
        "import sys\n"
        "import stealth_verify\n"
        "import stealth_verify.providers.audio_stt as stt_mod\n"
        "import stealth_verify.plugins.audio as audio_mod\n"
        "sr_p = stt_mod.SpeechRecognitionAudioProvider()\n"
        "wh_p = stt_mod.LocalWhisperAudioProvider()\n"
        "plugin = audio_mod.AudioPlugin()\n"
        "assert plugin.name == 'audio'\n"
        "assert sr_p is not None and wh_p is not None\n"
        f"forbidden = {forbidden!r}\n"
        "loaded = [name for name in forbidden if name in sys.modules]\n"
        "assert not loaded, f'Unexpected heavy imports loaded: {loaded}'\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", code],
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, (
        f"Subprocess failed:\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
    )


def test_import_root_async_verifier_loads_no_heavy_deps() -> None:
    forbidden = (
        *FORBIDDEN_MODULES,
        "cv2",
        "numpy",
        "torch",
        "whisper",
        "faster_whisper",
        "speech_recognition",
    )
    code = (
        "import sys\n"
        "import stealth_verify\n"
        "assert 'stealth_verify.async_verifier' not in sys.modules\n"
        "from stealth_verify import AsyncStealthVerifier\n"
        "assert AsyncStealthVerifier is stealth_verify.AsyncStealthVerifier\n"
        "assert 'AsyncStealthVerifier' in stealth_verify.__all__\n"
        "verifier = AsyncStealthVerifier()\n"
        "assert verifier is not None\n"
        f"forbidden = {forbidden!r}\n"
        "loaded = [name for name in forbidden if name in sys.modules]\n"
        "assert not loaded, f'Unexpected heavy imports loaded: {loaded}'\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", code],
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, (
        f"Subprocess failed:\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
    )


def test_import_upstream_captcha_plugin_loads_no_heavy_deps() -> None:
    forbidden = (*FORBIDDEN_MODULES, "cv2", "numpy")
    code = (
        "import sys\n"
        "import stealth_verify.plugins.upstream_captcha as uc_mod\n"
        "plugin = uc_mod.UpstreamCaptchaPlugin()\n"
        "assert plugin.name == 'upstream_captcha'\n"
        f"forbidden = {forbidden!r}\n"
        "loaded = [name for name in forbidden if name in sys.modules]\n"
        "assert not loaded, f'Unexpected heavy imports loaded: {loaded}'\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", code],
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, (
        f"Subprocess failed:\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
    )
