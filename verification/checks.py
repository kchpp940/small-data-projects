import sys
import json
import re
import ast
import importlib
from pathlib import Path
from typing import List, Dict, Any, Optional, Set

from .framework import BaseCheck, CheckResult, CheckStatus


class DependencyCheck(BaseCheck):
    name = "依赖检查"
    description = "检查项目所需的 Python 依赖是否齐全"

    def __init__(self, required_packages: Optional[List[str]] = None, **kwargs):
        super().__init__(**kwargs)
        self.required_packages = required_packages or []
        self.import_map = kwargs.get('import_map', {})

    def run(self, project_path: Path, context: Dict[str, Any]) -> CheckResult:
        missing = []
        available = []
        
        for pkg in self.required_packages:
            import_name = self.import_map.get(pkg, pkg)
            try:
                importlib.import_module(import_name)
                available.append(pkg)
            except ImportError:
                missing.append(pkg)

        if missing:
            return CheckResult(
                name=self.name,
                status=CheckStatus.FAIL,
                message=f"缺少 {len(missing)} 个依赖: {', '.join(missing)}",
                details={
                    "missing": missing,
                    "available": available,
                    "install_command": f"pip install {' '.join(missing)}",
                },
            )

        return CheckResult(
            name=self.name,
            status=CheckStatus.PASS,
            message=f"所有 {len(self.required_packages)} 个依赖都可用",
            details={"available": available},
        )


class NotebookDependencyCheck(BaseCheck):
    name = "Notebook 依赖检查"
    description = "从 notebook 中提取导入语句并检查依赖"

    def __init__(self, notebook_paths: Optional[List[str]] = None, 
                 optional_packages: Optional[List[str]] = None,
                 **kwargs):
        super().__init__(**kwargs)
        self.notebook_paths = notebook_paths or []
        self.optional_packages = set(optional_packages or [])
        self.import_aliases = {
            "sklearn": "scikit-learn",
            "PIL": "Pillow",
            "mpl_toolkits": "matplotlib",
        }

    def _is_local_module(self, module_name: str, project_path: Path) -> Optional[Path]:
        py_file = project_path / f"{module_name}.py"
        if py_file.exists():
            return py_file
        
        pkg_dir = project_path / module_name
        if pkg_dir.exists() and pkg_dir.is_dir():
            init_file = pkg_dir / "__init__.py"
            if init_file.exists():
                return pkg_dir
        
        return None

    def run(self, project_path: Path, context: Dict[str, Any]) -> CheckResult:
        all_imports: Set[str] = set()
        
        for nb_rel_path in self.notebook_paths:
            nb_path = project_path / nb_rel_path if not Path(nb_rel_path).is_absolute() else Path(nb_rel_path)
            if not nb_path.exists():
                continue
            
            try:
                with open(nb_path, "r", encoding="utf-8") as f:
                    nb = json.load(f)
                
                for cell in nb.get("cells", []):
                    if cell.get("cell_type") != "code":
                        continue
                    source = "".join(cell.get("source", []))
                    imports = self._extract_imports(source)
                    all_imports.update(imports)
            except Exception:
                continue

        missing_required = []
        missing_optional = []
        local_modules_missing = []
        local_modules_path_issue = []
        available = []
        pip_packages_to_install = []

        for imp in sorted(all_imports):
            base_import = imp.split(".")[0]
            if base_import == "utils":
                continue
            
            local_module_path = self._is_local_module(base_import, project_path)
            
            if local_module_path:
                if str(project_path) in sys.path:
                    try:
                        importlib.import_module(base_import)
                        available.append(f"{imp} (本地模块)")
                    except ImportError:
                        local_modules_path_issue.append({
                            "module": base_import,
                            "path": str(local_module_path),
                            "issue": f"请确认代码中先执行了: sys.path.insert(0, os.getcwd())",
                        })
                        if base_import in self.optional_packages:
                            missing_optional.append(imp)
                        else:
                            missing_required.append(imp)
                else:
                    local_modules_path_issue.append({
                        "module": base_import,
                        "path": str(local_module_path),
                        "issue": f"验证时项目目录未加入 sys.path，或 notebook 中未添加 sys.path.insert(0, ...)",
                    })
                    if base_import in self.optional_packages:
                        missing_optional.append(imp)
                    else:
                        missing_required.append(imp)
            else:
                try:
                    importlib.import_module(base_import)
                    available.append(imp)
                except ImportError:
                    if base_import in self.optional_packages:
                        missing_optional.append(imp)
                    else:
                        missing_required.append(imp)
                        pip_packages_to_install.append(base_import)

        context['notebook_imports'] = list(all_imports)

        details = {
            "available": available,
            "missing_optional": missing_optional,
        }

        if local_modules_missing:
            details["local_modules_missing"] = local_modules_missing
        
        if local_modules_path_issue:
            details["local_modules_path_issue"] = local_modules_path_issue

        if missing_required:
            message = f"缺少 {len(missing_required)} 个必需依赖"
            if pip_packages_to_install:
                details["install_command"] = f"pip install {' '.join(pip_packages_to_install)}"
            
            return CheckResult(
                name=self.name,
                status=CheckStatus.FAIL,
                message=message,
                details=details,
            )

        status = CheckStatus.PASS if not missing_optional else CheckStatus.WARNING
        msg = f"所有必需依赖可用"
        if missing_optional:
            msg += f"（{len(missing_optional)} 个可选依赖缺失: {', '.join(missing_optional)}）"

        return CheckResult(
            name=self.name,
            status=status,
            message=msg,
            details=details,
        )

    def _extract_imports(self, source: str) -> Set[str]:
        imports = set()
        try:
            tree = ast.parse(source)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        imports.add(alias.name.split(".")[0])
                elif isinstance(node, ast.ImportFrom):
                    if node.module:
                        imports.add(node.module.split(".")[0])
        except SyntaxError:
            pass
        return imports


class DataReadabilityCheck(BaseCheck):
    name = "数据可读性检查"
    description = "检查输入数据文件是否存在且可读"

    def __init__(self, data_files: Optional[List[str]] = None, 
                 use_loader: bool = False,
                 sample_type: Optional[str] = None,
                 **kwargs):
        super().__init__(**kwargs)
        self.data_files = data_files or []
        self.use_loader = use_loader
        self.sample_type = sample_type

    def run(self, project_path: Path, context: Dict[str, Any]) -> CheckResult:
        results = {}
        all_exist = True
        loader_available = False

        if self.use_loader:
            try:
                project_root = project_path
                for _ in range(5):
                    if (project_root / "utils").exists():
                        break
                    if project_root.parent == project_root:
                        break
                    project_root = project_root.parent
                
                if str(project_root) not in sys.path:
                    sys.path.insert(0, str(project_root))
                
                from utils import create_loader
                loader = create_loader(notebook_dir=project_path, assets_dir=project_root / "assets")
                loader_available = True
                context['loader'] = loader
            except Exception as e:
                return CheckResult(
                    name=self.name,
                    status=CheckStatus.FAIL,
                    message=f"无法初始化数据加载器: {e}",
                    error=e,
                )

        for rel_path in self.data_files:
            full_path = project_path / rel_path
            exists = full_path.exists()
            readable = False
            file_type = "unknown"
            size = None

            if exists:
                readable = full_path.is_file() and os.access(str(full_path), os.R_OK)
                try:
                    size = full_path.stat().st_size
                    file_type = self._detect_file_type(full_path)
                    
                    if readable and self.use_loader and loader_available:
                        if file_type == "csv":
                            try:
                                if self.sample_type:
                                    sample_df = loader.get_sample_data(self.sample_type)
                                df = loader.read_csv(rel_path, sample_data=sample_df if self.sample_type else None)
                                readable = True
                                results[rel_path] = {
                                    "status": "loaded",
                                    "rows": len(df),
                                    "columns": list(df.columns),
                                    "using_sample": not (project_path / rel_path).exists(),
                                }
                            except Exception as e:
                                results[rel_path] = {
                                    "status": "exists_but_cannot_load",
                                    "error": str(e),
                                }
                        elif file_type == "excel":
                            try:
                                if self.sample_type:
                                    sample_df = loader.get_sample_data(self.sample_type)
                                df = loader.read_excel(rel_path, sample_data=sample_df if self.sample_type else None)
                                readable = True
                                results[rel_path] = {
                                    "status": "loaded",
                                    "rows": len(df) if hasattr(df, '__len__') else "N/A",
                                    "using_sample": not (project_path / rel_path).exists(),
                                }
                            except Exception as e:
                                results[rel_path] = {
                                    "status": "exists_but_cannot_load",
                                    "error": str(e),
                                }
                        else:
                            results[rel_path] = {
                                "status": "exists",
                                "size": size,
                                "type": file_type,
                            }
                except Exception as e:
                    results[rel_path] = {"status": "error", "error": str(e)}
                    readable = False
            else:
                all_exist = False
                if self.use_loader and loader_available and self.sample_type:
                    try:
                        sample_df = loader.get_sample_data(self.sample_type)
                        results[rel_path] = {
                            "status": "sample_available",
                            "sample_rows": len(sample_df),
                            "sample_columns": list(sample_df.columns),
                        }
                    except Exception as e:
                        results[rel_path] = {
                            "status": "missing_no_sample",
                            "error": str(e),
                        }
                else:
                    results[rel_path] = {"status": "missing"}

        if not all_exist and not all(
            r.get("status") in ["sample_available", "loaded"] and r.get("using_sample", False)
            for r in results.values()
        ):
            missing_files = [f for f, r in results.items() if r.get("status") in ["missing", "missing_no_sample"]]
            if missing_files:
                return CheckResult(
                    name=self.name,
                    status=CheckStatus.FAIL,
                    message=f"缺少 {len(missing_files)} 个数据文件: {', '.join(missing_files)}",
                    details=results,
                )

        return CheckResult(
            name=self.name,
            status=CheckStatus.PASS,
            message=f"所有数据文件可用（{len(self.data_files)} 个）",
            details=results,
        )

    def _detect_file_type(self, path: Path) -> str:
        ext = path.suffix.lower()
        if ext in [".csv", ".tsv"]:
            return "csv"
        elif ext in [".xlsx", ".xls", ".xlsm"]:
            return "excel"
        elif ext in [".json"]:
            return "json"
        elif ext in [".shp", ".geojson", ".gpkg"]:
            return "geospatial"
        elif ext in [".png", ".jpg", ".jpeg", ".gif"]:
            return "image"
        return ext.lstrip(".") or "unknown"


import os


class NotebookSyntaxCheck(BaseCheck):
    name = "Notebook 语法检查"
    description = "检查 notebook 的所有 code cell 是否能编译通过"

    def __init__(self, notebook_paths: Optional[List[str]] = None, **kwargs):
        super().__init__(**kwargs)
        self.notebook_paths = notebook_paths or []

    def run(self, project_path: Path, context: Dict[str, Any]) -> CheckResult:
        all_errors = []
        total_cells = 0

        for nb_rel_path in self.notebook_paths:
            nb_path = project_path / nb_rel_path if not Path(nb_rel_path).is_absolute() else Path(nb_rel_path)
            
            if not nb_path.exists():
                all_errors.append({
                    "notebook": nb_rel_path,
                    "error": "Notebook 文件不存在",
                })
                continue

            try:
                with open(nb_path, "r", encoding="utf-8") as f:
                    nb = json.load(f)
            except json.JSONDecodeError as e:
                all_errors.append({
                    "notebook": nb_rel_path,
                    "error": f"JSON 解析失败: {e}",
                })
                continue

            code_cells = [c for c in nb.get("cells", []) if c.get("cell_type") == "code"]
            total_cells += len(code_cells)

            for i, cell in enumerate(code_cells):
                source = "".join(cell.get("source", []))
                if not source.strip():
                    continue
                
                try:
                    compile(source, f"{nb_path.name}_cell_{i}", "exec")
                except SyntaxError as e:
                    all_errors.append({
                        "notebook": nb_rel_path,
                        "cell": i,
                        "line": e.lineno,
                        "error": str(e),
                        "code_preview": source[:200] + ("..." if len(source) > 200 else ""),
                    })
                except Exception as e:
                    all_errors.append({
                        "notebook": nb_rel_path,
                        "cell": i,
                        "error": f"编译错误: {e}",
                    })

        context['notebook_total_cells'] = total_cells

        if all_errors:
            return CheckResult(
                name=self.name,
                status=CheckStatus.FAIL,
                message=f"发现 {len(all_errors)} 个语法错误",
                details={"errors": all_errors, "total_cells": total_cells},
            )

        return CheckResult(
            name=self.name,
            status=CheckStatus.PASS,
            message=f"所有 {len(self.notebook_paths)} 个 notebook 的 {total_cells} 个 code cell 语法正确",
            details={"total_cells": total_cells},
        )


class CoreFunctionCheck(BaseCheck):
    name = "核心函数执行检查"
    description = "执行 notebook 中的关键代码单元，验证核心分析逻辑"

    def __init__(self, notebook_path: str,
                 cell_indices: Optional[List[int]] = None,
                 setup_code: Optional[str] = None,
                 assertions: Optional[Dict[str, Any]] = None,
                 allowed_exceptions: Optional[List[str]] = None,
                 **kwargs):
        super().__init__(**kwargs)
        self.notebook_path = notebook_path
        self.cell_indices = cell_indices
        self.setup_code = setup_code
        self.assertions = assertions or {}
        self.allowed_exceptions = set(allowed_exceptions or [])

    def run(self, project_path: Path, context: Dict[str, Any]) -> CheckResult:
        import io
        
        nb_path = project_path / self.notebook_path if not Path(self.notebook_path).is_absolute() else Path(self.notebook_path)
        
        if not nb_path.exists():
            return CheckResult(
                name=self.name,
                status=CheckStatus.FAIL,
                message=f"Notebook 不存在: {self.notebook_path}",
            )

        try:
            with open(nb_path, "r", encoding="utf-8") as f:
                nb = json.load(f)
        except Exception as e:
            return CheckResult(
                name=self.name,
                status=CheckStatus.FAIL,
                message=f"无法读取 notebook: {e}",
                error=e,
            )

        code_cells = [c for c in nb.get("cells", []) if c.get("cell_type") == "code"]
        namespace: Dict[str, Any] = {"__builtins__": __builtins__}
        
        if str(project_path) not in sys.path:
            sys.path.insert(0, str(project_path))
        
        project_root = project_path
        for _ in range(5):
            if (project_root / "utils").exists():
                break
            if project_root.parent == project_root:
                break
            project_root = project_root.parent
        if str(project_root) not in sys.path:
            sys.path.insert(0, str(project_root))
        
        namespace['Path'] = __import__('pathlib').Path
        namespace['sys'] = sys
        namespace['project_root'] = project_root
        namespace['project_path'] = project_path

        if self.setup_code:
            try:
                exec(self.setup_code, namespace)
            except Exception as e:
                exc_type = type(e).__name__
                if exc_type in self.allowed_exceptions:
                    pass
                else:
                    return CheckResult(
                        name=self.name,
                        status=CheckStatus.FAIL,
                        message=f"Setup 代码执行失败: {e}",
                        error=e,
                    )

        if self.cell_indices is None:
            self.cell_indices = list(range(len(code_cells)))

        execution_results = []
        for idx in self.cell_indices:
            if idx >= len(code_cells):
                continue
            
            cell = code_cells[idx]
            source = "".join(cell.get("source", []))
            
            if not source.strip():
                execution_results.append({
                    "cell": idx,
                    "status": "skipped_empty",
                })
                continue

            try:
                stdout_capture = io.StringIO()
                old_stdout = sys.stdout
                sys.stdout = stdout_capture
                
                try:
                    exec(source, namespace)
                    output = stdout_capture.getvalue()
                finally:
                    sys.stdout = old_stdout

                execution_results.append({
                    "cell": idx,
                    "status": "success",
                    "output": output[:500] if output else "",
                })

            except Exception as e:
                exc_type = type(e).__name__
                if exc_type in self.allowed_exceptions:
                    execution_results.append({
                        "cell": idx,
                        "status": "allowed_exception",
                        "exception": exc_type,
                        "message": str(e),
                    })
                else:
                    return CheckResult(
                        name=self.name,
                        status=CheckStatus.FAIL,
                        message=f"Cell {idx} 执行失败: {e}",
                        details={
                            "cell": idx,
                            "error": str(e),
                            "code_preview": source[:300],
                            "execution_results": execution_results,
                        },
                        error=e,
                    )

        assertion_results = {}
        all_assertions_passed = True
        
        for var_name, check in self.assertions.items():
            if callable(check):
                try:
                    value = namespace.get(var_name)
                    passed = check(value)
                    assertion_results[var_name] = {
                        "passed": passed,
                        "value_type": type(value).__name__,
                    }
                    if not passed:
                        all_assertions_passed = False
                except Exception as e:
                    assertion_results[var_name] = {
                        "passed": False,
                        "error": str(e),
                    }
                    all_assertions_passed = False

        context['executed_namespace'] = namespace
        context['execution_results'] = execution_results

        if not all_assertions_passed:
            return CheckResult(
                name=self.name,
                status=CheckStatus.FAIL,
                message=f"部分断言失败",
                details={
                    "execution_results": execution_results,
                    "assertion_results": assertion_results,
                },
            )

        return CheckResult(
            name=self.name,
            status=CheckStatus.PASS,
            message=f"成功执行 {len(execution_results)} 个 cell，所有断言通过",
            details={
                "execution_results": execution_results,
                "assertion_results": assertion_results,
            },
        )


class ChartGenerationCheck(BaseCheck):
    name = "图表生成检查"
    description = "验证关键图表能够生成"

    def __init__(self, chart_functions: Optional[List[Dict[str, Any]]] = None,
                 notebook_path: Optional[str] = None,
                 cell_indices: Optional[List[int]] = None,
                 save_output: bool = False,
                 output_dir: Optional[str] = None,
                 **kwargs):
        super().__init__(**kwargs)
        self.chart_functions = chart_functions or []
        self.notebook_path = notebook_path
        self.cell_indices = cell_indices
        self.save_output = save_output
        self.output_dir = output_dir

    def run(self, project_path: Path, context: Dict[str, Any]) -> CheckResult:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt

        chart_results = []
        all_passed = True

        if self.chart_functions:
            namespace = context.get('executed_namespace', {})
            
            for chart_spec in self.chart_functions:
                func_name = chart_spec.get('function')
                chart_name = chart_spec.get('name', func_name)
                args = chart_spec.get('args', [])
                kwargs_spec = chart_spec.get('kwargs', {})
                
                if func_name not in namespace:
                    chart_results.append({
                        "name": chart_name,
                        "status": "function_not_found",
                    })
                    all_passed = False
                    continue

                try:
                    plt.figure()
                    func = namespace[func_name]
                    
                    if callable(func):
                        result = func(*args, **kwargs_spec)
                    else:
                        result = func
                    
                    fig = plt.gcf()
                    
                    if self.save_output and self.output_dir:
                        out_dir = Path(self.output_dir)
                        out_dir.mkdir(parents=True, exist_ok=True)
                        safe_name = re.sub(r'[^\w\-]', '_', chart_name)
                        fig.savefig(out_dir / f"{safe_name}.png", dpi=100, bbox_inches='tight')
                    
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

        if self.notebook_path and self.cell_indices:
            nb_path = project_path / self.notebook_path if not Path(self.notebook_path).is_absolute() else Path(self.notebook_path)
            
            if nb_path.exists():
                try:
                    with open(nb_path, "r", encoding="utf-8") as f:
                        nb = json.load(f)
                    
                    code_cells = [c for c in nb.get("cells", []) if c.get("cell_type") == "code"]
                    namespace = context.get('executed_namespace', {})
                    
                    for idx in self.cell_indices:
                        if idx >= len(code_cells):
                            continue
                        
                        cell = code_cells[idx]
                        source = "".join(cell.get("source", []))
                        
                        has_plot = any(kw in source for kw in ['plt.', 'fig.', 'ax.', 'seaborn', 'sns.'])
                        if not has_plot:
                            continue
                        
                        try:
                            plt.figure()
                            exec(source, namespace)
                            
                            fig = plt.gcf()
                            chart_results.append({
                                "name": f"cell_{idx}",
                                "status": "success",
                                "has_axes": len(fig.axes) > 0,
                            })
                            plt.close('all')
                            
                        except Exception as e:
                            chart_results.append({
                                "name": f"cell_{idx}",
                                "status": "failed",
                                "error": str(e),
                            })
                            all_passed = False
                            plt.close('all')
                            
                except Exception as e:
                    chart_results.append({
                        "name": "notebook_parsing",
                        "status": "failed",
                        "error": str(e),
                    })
                    all_passed = False

        if not all_passed:
            failed = [r for r in chart_results if r.get("status") != "success"]
            return CheckResult(
                name=self.name,
                status=CheckStatus.FAIL,
                message=f"{len(failed)} 个图表生成失败",
                details={"chart_results": chart_results},
            )

        has_config = bool(self.chart_functions) or bool(self.cell_indices)
        if has_config and len(chart_results) == 0:
            return CheckResult(
                name=self.name,
                status=CheckStatus.WARNING,
                message=f"配置了图表检查但未生成任何图表（请检查 chart_cells 或 chart_functions 配置）",
                details={"chart_results": chart_results, "warning": "未检测到有效的图表生成代码"},
            )

        return CheckResult(
            name=self.name,
            status=CheckStatus.PASS,
            message=f"所有 {len(chart_results)} 个图表生成成功",
            details={"chart_results": chart_results},
        )


class UtilsIntegrationCheck(BaseCheck):
    name = "Utils 集成检查"
    description = "验证 notebook 正确使用了 utils 模块"

    def __init__(self, notebook_paths: Optional[List[str]] = None,
                 required_calls: Optional[List[str]] = None,
                 **kwargs):
        super().__init__(**kwargs)
        self.notebook_paths = notebook_paths or []
        self.required_calls = required_calls or ['from utils import', 'create_loader', 'init_notebook_loader']

    def run(self, project_path: Path, context: Dict[str, Any]) -> CheckResult:
        results = {}
        all_good = True

        for nb_rel_path in self.notebook_paths:
            nb_path = project_path / nb_rel_path if not Path(nb_rel_path).is_absolute() else Path(nb_rel_path)
            
            if not nb_path.exists():
                results[nb_rel_path] = {"status": "not_found"}
                all_good = False
                continue

            try:
                with open(nb_path, "r", encoding="utf-8") as f:
                    nb = json.load(f)
            except Exception:
                results[nb_rel_path] = {"status": "parse_error"}
                all_good = False
                continue

            found_calls = {}
            for call in self.required_calls:
                found_calls[call] = []

            code_cells = [c for c in nb.get("cells", []) if c.get("cell_type") == "code"]
            for i, cell in enumerate(code_cells):
                source = "".join(cell.get("source", []))
                for call in self.required_calls:
                    if call in source:
                        found_calls[call].append(i)

            missing = [call for call, locations in found_calls.items() if not locations]
            if missing:
                results[nb_rel_path] = {
                    "status": "missing_calls",
                    "missing": missing,
                    "found": {k: v for k, v in found_calls.items() if v},
                }
                all_good = False
            else:
                results[nb_rel_path] = {
                    "status": "ok",
                    "found": found_calls,
                }

        if not all_good:
            return CheckResult(
                name=self.name,
                status=CheckStatus.FAIL,
                message="部分 notebook 缺少 utils 集成",
                details=results,
            )

        return CheckResult(
            name=self.name,
            status=CheckStatus.PASS,
            message=f"所有 {len(self.notebook_paths)} 个 notebook 都正确使用了 utils 模块",
            details=results,
        )
