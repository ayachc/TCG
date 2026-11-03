"""Model parameters for the test-generation and code phases."""

from typing import Any, Dict


def phase_parameters(config: Dict[str, Any], temperature: float) -> Dict[str, Any]:
    parameters = dict(config["api_params"])
    if "claude" in config["model_name"].lower():
        parameters.pop("temperature", None)
    else:
        parameters["temperature"] = temperature
    return parameters
