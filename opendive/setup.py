"""Local readiness checks shared by the app and command line."""

import importlib.util
import os
import sys
from . import local_api, models, sandbox

TASK = "Create a folder called Kyoto, then save a note saying Train at 9 AM, then add a task called Pack camera"


def speech_available():
    return models.packaged_voice() or (
        (models.SPEECH / "model.safetensors").is_file()
        and bool(importlib.util.find_spec("transformers"))
    )


def checks(catalog, *, native, speech, grants):
    installed = [m for m in catalog if m["id"] != "rules"]
    vision = [m for m in installed if m["vision"]]
    missing = []
    if grants is not None:
        missing = [
            name
            for key, name in (
                ("screen", "Screen Recording"),
                ("input", "Input Monitoring"),
                ("accessibility", "Accessibility"),
            )
            if not grants.get(key)
        ]

    def item(name, ready, hint):
        return dict(name=name, ready=bool(ready), hint=hint)

    if not native:
        hint = (
            "Use an X11 session for desktop actions. The sandbox works on Wayland."
            if sys.platform.startswith("linux") and os.getenv("WAYLAND_DISPLAY")
            else "Install the desktop dependencies and run from a supported display session."
        )
    elif missing:
        hint = "Open Mac setup to enable " + ", ".join(missing) + "."
    elif not vision:
        hint = "Add a vision model for desktop tasks."
    else:
        hint = "Ready to try Review. Check the proposed action before every click."
    results = dict(
        sandbox=item("Sandbox", True, "Quick commands work without a download."),
        models=item(
            "AI models",
            installed,
            f"{len(installed)} detected."
            if installed
            else "Add a model below and refresh.",
        ),
        vision=item(
            "Screen reasoning",
            vision,
            f"{len(vision)} vision models detected."
            if vision
            else "Add a vision model to work with screenshots.",
        ),
        voice=item(
            "Voice input",
            speech,
            "Local speech model detected."
            if speech
            else "See Settings for Whisper setup.",
        ),
        desktop=item("Desktop review", native and vision and not missing, hint),
    )
    if os.getenv("OPENDIVE_LOCAL_PORT"):
        count = sum(m.get("provider") == "Local API" for m in installed)
        results["api"] = item(
            "Local API",
            count,
            f"{count} models at 127.0.0.1 on port {local_api.port()}."
            if count
            else "Check OPENDIVE_LOCAL_PORT and the local /v1/models response.",
        )
    return results


def diagnose(catalog, native, speech):
    grants = None
    if native and sys.platform == "darwin":
        from . import macos

        try:
            grants = macos.permissions()
        except (ImportError, RuntimeError, OSError):
            grants = {}
    return checks(catalog, native=native, speech=speech, grants=grants)


def preview(model):
    """Exercise the actual planner on an empty, temporary state with no desktop inputs."""
    state = sandbox.empty()
    actions, ms = sandbox.plan(model, TASK, state)
    frames = sandbox.simulate(state, actions)
    target = dict(
        sandbox.empty(),
        app="Tasks",
        folders=["Kyoto"],
        notes=["Train at 9 AM"],
        tasks=[dict(text="Pack camera", done=False)],
    )
    passed = frames[-1]["state"] == target
    return dict(
        task=TASK,
        passed=passed,
        actions=actions,
        ms=ms,
        steps=[f["message"] for f in frames],
        error=""
        if passed
        else "The result differs from the requested folder, note or task. Try another model.",
    )
