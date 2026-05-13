import json
import csv
import warnings
from pathlib import Path
from datetime import datetime
from typing import Any, Optional, Union, Dict, List
from dataclasses import dataclass, asdict, field

try:
    import matplotlib.pyplot as plt
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False

try:
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False


@dataclass
class OutputMetadata:
    timestamp: str
    chart_name: str
    output_type: str
    file_path: str
    source_data: List[str] = field(default_factory=list)
    script_path: Optional[str] = None
    notebook_path: Optional[str] = None
    data_mode: str = "unknown"
    additional_info: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class OutputManager:
    SUPPORTED_TYPES = ["png", "html", "csv", "json"]
    
    def __init__(
        self,
        notebook_dir: Optional[Union[str, Path]] = None,
        output_root: Optional[Union[str, Path]] = None,
        script_path: Optional[Union[str, Path]] = None,
        notebook_path: Optional[Union[str, Path]] = None,
        data_mode: str = "unknown",
    ):
        if notebook_dir is None:
            notebook_dir = Path.cwd()
        
        self.notebook_dir = Path(notebook_dir)
        self.project_root = self._find_project_root()
        
        if output_root is None:
            self.output_root = self.notebook_dir / "outputs"
        else:
            self.output_root = Path(output_root)
        
        self.script_path = str(script_path) if script_path else None
        self.notebook_path = str(notebook_path) if notebook_path else self._auto_detect_notebook()
        self.data_mode = data_mode
        
        self._manifest_path = self.output_root / "output_manifest.json"
        self._manifest: Dict[str, Any] = self._load_manifest()
        self._records: List[OutputMetadata] = []
        
        self.output_root.mkdir(parents=True, exist_ok=True)
    
    def _find_project_root(self) -> Path:
        current = self.notebook_dir
        for _ in range(10):
            if (current / "README.md").exists() or (current / ".git").exists():
                return current
            if current.parent == current:
                break
            current = current.parent
        return self.notebook_dir
    
    def _auto_detect_notebook(self) -> Optional[str]:
        notebooks = list(self.notebook_dir.glob("*.ipynb"))
        if len(notebooks) == 1:
            return str(notebooks[0].name)
        return None
    
    def _load_manifest(self) -> Dict[str, Any]:
        if self._manifest_path.exists():
            try:
                with open(self._manifest_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {
            "project": self.project_root.name if self.project_root else "unknown",
            "notebook_directory": str(self.notebook_dir),
            "generated_at": None,
            "total_outputs": 0,
            "outputs": [],
        }
    
    def _save_manifest(self):
        self._manifest["generated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._manifest["total_outputs"] = len(self._manifest["outputs"])
        
        with open(self._manifest_path, "w", encoding="utf-8") as f:
            json.dump(self._manifest, f, ensure_ascii=False, indent=2)
    
    def _record_output(
        self,
        chart_name: str,
        output_type: str,
        file_path: Path,
        source_data: Optional[List[Union[str, Path]]] = None,
        **additional_info,
    ) -> OutputMetadata:
        source_data_list = []
        if source_data:
            for s in source_data:
                if s:
                    p = Path(s)
                    if p.exists():
                        try:
                            source_data_list.append(str(p.relative_to(self.project_root)))
                        except ValueError:
                            source_data_list.append(str(p))
                    else:
                        source_data_list.append(str(s))
        
        try:
            rel_path = str(file_path.relative_to(self.project_root))
        except ValueError:
            rel_path = str(file_path)
        
        record = OutputMetadata(
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            chart_name=chart_name,
            output_type=output_type,
            file_path=rel_path,
            source_data=source_data_list,
            script_path=self.script_path,
            notebook_path=self.notebook_path,
            data_mode=self.data_mode,
            additional_info=additional_info,
        )
        
        self._records.append(record)
        self._manifest["outputs"].append(record.to_dict())
        self._save_manifest()
        
        return record
    
    def save_figure(
        self,
        chart_name: str,
        fig=None,
        source_data: Optional[List[Union[str, Path]]] = None,
        filename: Optional[str] = None,
        dpi: int = 150,
        bbox_inches: str = "tight",
        **save_kwargs,
    ) -> Path:
        if not HAS_MATPLOTLIB:
            raise ImportError("matplotlib is required for save_figure")
        
        if fig is None:
            fig = plt.gcf()
        
        if filename is None:
            safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in chart_name)
            filename = f"{safe_name}.png"
        elif not filename.lower().endswith(".png"):
            filename = f"{filename}.png"
        
        output_path = self.output_root / filename
        
        fig.savefig(
            output_path,
            dpi=dpi,
            bbox_inches=bbox_inches,
            **save_kwargs,
        )
        
        record = self._record_output(
            chart_name=chart_name,
            output_type="png",
            file_path=output_path,
            source_data=source_data,
            dpi=dpi,
        )
        
        print(f"[OutputManager] Saved PNG: {filename}")
        print(f"                Chart: {chart_name}")
        print(f"                Time:  {record.timestamp}")
        
        return output_path
    
    def save_csv(
        self,
        chart_name: str,
        data: Any,
        source_data: Optional[List[Union[str, Path]]] = None,
        filename: Optional[str] = None,
        **csv_kwargs,
    ) -> Path:
        if filename is None:
            safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in chart_name)
            filename = f"{safe_name}.csv"
        elif not filename.lower().endswith(".csv"):
            filename = f"{filename}.csv"
        
        output_path = self.output_root / filename
        
        if HAS_PANDAS and isinstance(data, pd.DataFrame):
            data.to_csv(output_path, **csv_kwargs)
        elif isinstance(data, (list, tuple)):
            with open(output_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerows(data)
        elif isinstance(data, str):
            output_path.write_text(data, encoding="utf-8")
        else:
            raise ValueError(
                "Unsupported data type. Use pandas DataFrame, list of rows, or CSV string."
            )
        
        record = self._record_output(
            chart_name=chart_name,
            output_type="csv",
            file_path=output_path,
            source_data=source_data,
        )
        
        print(f"[OutputManager] Saved CSV: {filename}")
        print(f"                Chart: {chart_name}")
        print(f"                Time:  {record.timestamp}")
        
        return output_path
    
    def save_html(
        self,
        chart_name: str,
        html_content: str,
        source_data: Optional[List[Union[str, Path]]] = None,
        filename: Optional[str] = None,
    ) -> Path:
        if filename is None:
            safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in chart_name)
            filename = f"{safe_name}.html"
        elif not filename.lower().endswith(".html"):
            filename = f"{filename}.html"
        
        output_path = self.output_root / filename
        output_path.write_text(html_content, encoding="utf-8")
        
        record = self._record_output(
            chart_name=chart_name,
            output_type="html",
            file_path=output_path,
            source_data=source_data,
        )
        
        print(f"[OutputManager] Saved HTML: {filename}")
        print(f"                Chart: {chart_name}")
        print(f"                Time:  {record.timestamp}")
        
        return output_path
    
    def save_json(
        self,
        chart_name: str,
        data: Any,
        source_data: Optional[List[Union[str, Path]]] = None,
        filename: Optional[str] = None,
    ) -> Path:
        if filename is None:
            safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in chart_name)
            filename = f"{safe_name}.json"
        elif not filename.lower().endswith(".json"):
            filename = f"{filename}.json"
        
        output_path = self.output_root / filename
        
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        record = self._record_output(
            chart_name=chart_name,
            output_type="json",
            file_path=output_path,
            source_data=source_data,
        )
        
        print(f"[OutputManager] Saved JSON: {filename}")
        print(f"                Chart: {chart_name}")
        print(f"                Time:  {record.timestamp}")
        
        return output_path
    
    def list_outputs(self, output_type: Optional[str] = None) -> List[Dict[str, Any]]:
        outputs = self._manifest.get("outputs", [])
        if output_type:
            outputs = [o for o in outputs if o.get("output_type") == output_type]
        return outputs
    
    def get_manifest(self) -> Dict[str, Any]:
        return self._manifest.copy()
    
    def print_summary(self):
        outputs = self._manifest.get("outputs", [])
        
        print("\n" + "=" * 60)
        print("  OutputManager Summary")
        print("=" * 60)
        print(f"\n  Notebook Directory: {self.notebook_dir}")
        print(f"  Output Directory:   {self.output_root}")
        print(f"  Notebook:           {self.notebook_path or 'Auto-detect'}")
        print(f"  Script:             {self.script_path or 'N/A'}")
        print(f"  Data Mode:          {self.data_mode}")
        print(f"\n  Total Outputs:      {len(outputs)}")
        
        if outputs:
            print("\n  Generated Files:")
            for i, out in enumerate(outputs, 1):
                print(f"    {i}. [{out['output_type'].upper()}] {out['chart_name']}")
                print(f"       File: {out['file_path']}")
                print(f"       Time: {out['timestamp']}")
                if out.get('source_data'):
                    print(f"       Data: {', '.join(out['source_data'])}")
        
        print("\n" + "=" * 60 + "\n")


def init_output_manager(
    notebook_dir: Optional[Union[str, Path]] = None,
    output_root: Optional[Union[str, Path]] = None,
    script_path: Optional[Union[str, Path]] = None,
    notebook_path: Optional[Union[str, Path]] = None,
    data_mode: str = "unknown",
    verbose: bool = True,
) -> OutputManager:
    if notebook_dir is None:
        notebook_dir = Path.cwd()
    
    project_root = Path(notebook_dir)
    for _ in range(10):
        if (project_root / "utils").exists() or (project_root / "README.md").exists():
            break
        if project_root.parent == project_root:
            break
        project_root = project_root.parent
    
    manager = OutputManager(
        notebook_dir=notebook_dir,
        output_root=output_root,
        script_path=script_path,
        notebook_path=notebook_path,
        data_mode=data_mode,
    )
    
    if verbose:
        print(f"[OutputManager] Initialized successfully")
        print(f"              Notebook dir: {notebook_dir}")
        print(f"              Output dir:   {manager.output_root}")
        if manager.notebook_path:
            print(f"              Notebook:     {manager.notebook_path}")
        if manager.script_path:
            print(f"              Script:       {manager.script_path}")
        print(f"              Data Mode:    {manager.data_mode}")
    
    return manager


__all__ = ["OutputManager", "OutputMetadata", "init_output_manager"]
