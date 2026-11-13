"""
Tests for Hydrogen AST Code Slicer
"""
import sys
from pathlib import Path

root_dir = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "hydrogen-router"))

from hydrogen_router.ast_slicer import ast_slicer


def test_python_ast_slicing():
    sample_code = """
import os
import sys

class ModelWorker:
    def __init__(self, name):
        self.name = name

    def execute_complex_task(self):
        # 50 lines of complex logic
        x = 10
        y = 20
        return x + y

def target_function():
    return "TARGET_REACHED"

def irrelevant_function():
    # Long irrelevant logic
    pass
"""
    res = ast_slicer.slice_python(sample_code, target_symbols=["target_function"])
    assert res["success"] is True
    assert "target_function" in res["symbols"]
    assert "TARGET_REACHED" in res["compressed_code"]
    assert res["compression_ratio_pct"] > 0


def test_typescript_slicing():
    sample_ts = """
import { useState, useEffect } from 'react';
import { useJarvisHudStore } from '@/store/hudStore';

export interface HudConfig {
  theme: string;
  refreshRate: number;
}

export function CommandStream() {
  const [input, setInput] = useState('');
  // 100 lines of implementation
  return null;
}
"""
    res = ast_slicer.slice_typescript(sample_ts)
    assert res["success"] is True
    assert "HudConfig" in res["compressed_code"]
    assert "CommandStream" in res["compressed_code"]
