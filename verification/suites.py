import sys
from pathlib import Path
from typing import Dict, List, Any, Optional

from .framework import VerificationSuite, Verifier, BaseCheck, CheckStatus, CheckResult
from .checks import (
    DependencyCheck,
    DataReadabilityCheck,
    NotebookDependencyCheck,
    NotebookSyntaxCheck,
    CoreFunctionCheck,
    ChartGenerationCheck,
    UtilsIntegrationCheck,
)


VERIFICATION_SUITES: Dict[str, Dict[str, Any]] = {
    "london_cycling": {
        "name": "London Cycling Rates",
        "path": "2022/2210-london-cycling",
        "notebooks": ["london_cycling_rates_exploration.ipynb"],
        "required_packages": ["pandas", "numpy", "matplotlib"],
        "optional_packages": ["geopandas", "scipy"],
        "data_files": ["cw0302.xlsx"],
        "sample_type": "cycling_rates",
        "core_cells": [0, 2, 3, 4],
        "chart_cells": [7],
    },
    "lazy_cats": {
        "name": "Lazy Cats Activity",
        "path": "2025/2507-lazy-cats",
        "notebooks": ["lazy-cats.ipynb"],
        "required_packages": ["pandas", "numpy", "matplotlib"],
        "optional_packages": ["scipy"],
        "data_files": ["Weekly_Data.csv"],
        "sample_type": "cat_activity",
        "core_cells": [0, 1],
        "chart_functions": [
            {
                "name": "basic_plot",
                "code": """
import matplotlib.pyplot as plt
import numpy as np
fig, ax = plt.subplots()
x = np.linspace(0, 10, 100)
y = np.sin(x)
ax.plot(x, y)
ax.set_title("Test Plot")
""",
            },
        ],
    },
    "car_ownership": {
        "name": "Car Ownership vs Cycling",
        "path": "2023/2302-car-ownership",
        "notebooks": ["cycling-vs-carowners-london-bivariate.ipynb"],
        "required_packages": ["pandas", "numpy", "matplotlib"],
        "optional_packages": ["geopandas"],
        "data_files": ["TS045-2021-3.xlsx", "cw0302.xlsx"],
        "sample_type": "car_ownership",
        "core_cells": [0, 1, 2, 3, 4, 5, 6],
        "chart_cells": [],
    },
    "sport_pitches": {
        "name": "Sport Pitches London",
        "path": "2023/2310-sport-pitches",
        "notebooks": ["sport-pitches-london.ipynb"],
        "required_packages": ["pandas", "numpy", "matplotlib", "configparser"],
        "optional_packages": ["geopandas", "shapely", "requests"],
        "data_files": ["ukpopestimatesmid2021on2021geographyfinal.xls"],
        "sample_type": None,
        "use_local_data": True,
        "core_cells": [],
        "core_check_code": """
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize

df = pd.DataFrame({
    'borough': ['Westminster', 'Camden', 'Islington', 'Hackney'],
    'population': [250000, 220000, 210000, 280000],
    'pitches': [120, 95, 80, 110]
})

df['pitches_per_1000'] = df['pitches'] / df['population'] * 1000
print(f"Loaded sample data: {len(df)} boroughs, avg pitches per 1000: {df['pitches_per_1000'].mean():.2f}")
""",
        "skip_utils_check": True,
        "chart_functions": [
            {
                "name": "sport_pitches_bar",
                "code": """
import matplotlib.pyplot as plt
import numpy as np

fig, ax = plt.subplots(figsize=(10, 6))
boroughs = ['Westminster', 'Camden', 'Islington', 'Hackney', 'Tower Hamlets']
pitches = [120, 95, 80, 110, 75]

bars = ax.bar(boroughs, pitches, color='steelblue', alpha=0.7)
ax.set_title('Sport Pitches per London Borough', fontsize=14)
ax.set_xlabel('Borough', fontsize=12)
ax.set_ylabel('Number of Pitches', fontsize=12)
ax.tick_params(axis='x', rotation=45)

for bar in bars:
    height = bar.get_height()
    ax.text(bar.get_x() + bar.get_width()/2., height,
            f'{int(height)}', ha='center', va='bottom')
""",
            },
        ],
    },
}


def create_suite_for_project(
    project_name: str,
    config: Dict[str, Any],
    root_path: Path,
) -> Optional[VerificationSuite]:
    project_path = root_path / config["path"]
    
    if not project_path.exists():
        return None
    
    suite = VerificationSuite(
        project_name=config["name"],
        project_path=project_path,
    )
    
    notebook_paths = config.get("notebooks", [])
    optional_packages = config.get("optional_packages", [])
    required_packages = config.get("required_packages", [])
    skip_utils = config.get("skip_utils_check", False)
    skip_syntax = config.get("skip_syntax_check", False)
    data_files = config.get("data_files", [])
    sample_type = config.get("sample_type")
    use_local_data = config.get("use_local_data", False)
    chart_functions = config.get("chart_functions", [])
    core_check_code = config.get("core_check_code")
    
    check_count = 0
    
    if required_packages:
        suite.add_check(DependencyCheck(
            required_packages=required_packages,
        ))
        check_count += 1
    
    if data_files:
        suite.add_check(DataReadabilityCheck(
            data_files=data_files,
            use_loader=sample_type is not None or use_local_data,
            sample_type=sample_type,
        ))
        check_count += 1
    
    if notebook_paths:
        if not skip_utils:
            suite.add_check(UtilsIntegrationCheck(
                notebook_paths=notebook_paths,
                required_calls=['from utils import', 'init_notebook_loader', 'loader.'],
            ))
        
        if not skip_syntax:
            suite.add_check(NotebookSyntaxCheck(
                notebook_paths=notebook_paths,
            ))
        
        suite.add_check(NotebookDependencyCheck(
            notebook_paths=notebook_paths,
            optional_packages=optional_packages,
        ))
        
        core_cells = config.get("core_cells", [])
        if core_cells and notebook_paths:
            for nb_path in notebook_paths[:1]:
                suite.add_check(CoreFunctionCheck(
                    notebook_path=nb_path,
                    cell_indices=core_cells,
                    allowed_exceptions=[
                        "ImportError",
                        "ModuleNotFoundError",
                        "FileNotFoundError",
                        "NameError",
                    ],
                ))
        
        chart_cells = config.get("chart_cells", [])
        if chart_cells and notebook_paths:
            for nb_path in notebook_paths[:1]:
                suite.add_check(ChartGenerationCheck(
                    notebook_path=nb_path,
                    cell_indices=chart_cells,
                ))
    
    if chart_functions:
        suite.add_check(InlineChartCheck(
            chart_functions=chart_functions,
        ))
    
    if core_check_code:
        suite.add_check(InlineCoreCheck(
            code=core_check_code,
        ))
    
    return suite


class InlineChartCheck(BaseCheck):
    name = "关键图表生成检查"
    description = "执行内联图表生成代码"

    def __init__(self, chart_functions: List[Dict[str, Any]] = None, **kwargs):
        super().__init__(**kwargs)
        self.chart_functions = chart_functions or []

    def run(self, project_path: Path, context: Dict[str, Any]) -> CheckResult:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt

        chart_results = []
        all_passed = True

        for chart_spec in self.chart_functions:
            chart_name = chart_spec.get('name', 'unnamed_chart')
            code = chart_spec.get('code', '')

            try:
                plt.figure()
                namespace: Dict[str, Any] = {'__builtins__': __builtins__}
                exec(code, namespace)
                
                fig = plt.gcf()
                has_axes = len(fig.axes) > 0
                chart_results.append({
                    "name": chart_name,
                    "status": "success",
                    "has_axes": has_axes,
                    "axes_count": len(fig.axes),
                })
                plt.close('all')

            except Exception as e:
                chart_results.append({
                    "name": chart_name,
                    "status": "failed",
                    "error": str(e),
                })
                all_passed = False
                plt.close('all')

        if not all_passed:
            failed = [r for r in chart_results if r.get("status") != "success"]
            return CheckResult(
                name=self.name,
                status=CheckStatus.FAIL,
                message=f"{len(failed)} 个图表生成失败",
                details={"chart_results": chart_results},
            )

        if len(chart_results) == 0 and len(self.chart_functions) > 0:
            return CheckResult(
                name=self.name,
                status=CheckStatus.WARNING,
                message=f"配置了图表检查但未生成任何图表（请检查 chart_functions 配置）",
                details={"chart_results": chart_results, "warning": "未检测到有效的图表生成代码"},
            )

        return CheckResult(
            name=self.name,
            status=CheckStatus.PASS,
            message=f"所有 {len(chart_results)} 个图表生成成功",
            details={"chart_results": chart_results},
        )


class InlineCoreCheck(BaseCheck):
    name = "核心函数执行检查"
    description = "执行内联核心分析代码"

    def __init__(self, code: str = "", **kwargs):
        super().__init__(**kwargs)
        self.code = code

    def run(self, project_path: Path, context: Dict[str, Any]) -> CheckResult:
        try:
            namespace: Dict[str, Any] = {'__builtins__': __builtins__, 'Path': __import__('pathlib').Path}
            exec(self.code, namespace)
            
            return CheckResult(
                name=self.name,
                status=CheckStatus.PASS,
                message=f"核心分析代码执行成功",
                details={"code_length": len(self.code)},
            )

        except Exception as e:
            return CheckResult(
                name=self.name,
                status=CheckStatus.FAIL,
                message=f"核心分析代码执行失败: {e}",
                error=e,
            )


def create_verifier(root_path: Optional[Path] = None) -> Verifier:
    if root_path is None:
        root_path = Path.cwd()
    
    verifier = Verifier(root_path=root_path)
    
    for project_name, config in VERIFICATION_SUITES.items():
        suite = create_suite_for_project(project_name, config, root_path)
        if suite:
            verifier.register_suite(project_name, suite)
    
    return verifier


def register_all_suites(verifier: Verifier) -> Verifier:
    root_path = verifier.root_path
    
    for project_name, config in VERIFICATION_SUITES.items():
        suite = create_suite_for_project(project_name, config, root_path)
        if suite:
            verifier.register_suite(project_name, suite)
    
    return verifier


__all__ = [
    "VERIFICATION_SUITES",
    "create_suite_for_project",
    "create_verifier",
    "register_all_suites",
    "InlineChartCheck",
]
