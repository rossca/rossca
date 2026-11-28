"""Generate the tiny ONNX model used by HardwareCapabilityService.

The model computes ``relu(x @ W + b)`` with fixed, seeded weights, so every
execution provider can be checked against a NumPy reference. Run:

    python scripts/make_probe_model.py

Requires the ``onnx`` dev dependency. The generated file is committed so the
application itself only needs onnxruntime.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

OUT = Path(__file__).resolve().parents[1] / "src" / "nexus_vision" / "resources" / "probe.onnx"
DIM = 128


def build() -> onnx.ModelProto:
    rng = np.random.default_rng(20261128)
    w = rng.standard_normal((DIM, DIM), dtype=np.float32) * 0.05
    b = rng.standard_normal((DIM,), dtype=np.float32) * 0.05
    graph = helper.make_graph(
        nodes=[
            helper.make_node("MatMul", ["x", "W"], ["xw"]),
            helper.make_node("Add", ["xw", "b"], ["xwb"]),
            helper.make_node("Relu", ["xwb"], ["y"]),
        ],
        name="nexus_probe",
        inputs=[helper.make_tensor_value_info("x", TensorProto.FLOAT, ["N", DIM])],
        outputs=[helper.make_tensor_value_info("y", TensorProto.FLOAT, ["N", DIM])],
        initializer=[numpy_helper.from_array(w, "W"), numpy_helper.from_array(b, "b")],
    )
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 13)])
    model.ir_version = 8  # readable by onnxruntime >= 1.10
    onnx.checker.check_model(model)
    return model


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    onnx.save(build(), OUT)
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")
