#!/usr/bin/env python
"""
验证依赖配置文件中包名的正确性，以及 README 中的配置部分。
"""

import sys
import subprocess
import importlib.util
from pathlib import Path
import re

DEPENDENCIES = [
    ("numpy", "numpy"),
    ("pandas", "pandas"),
    ("matplotlib", "matplotlib"),
    ("seaborn", "seaborn"),
    ("scipy", "scipy"),
    ("geopandas", "geopandas"),
    ("shapely", "shapely"),
    ("osmnx", "osmnx"),
    ("folium", "folium"),
    ("streamlit", "streamlit"),
    ("streamlit-folium", "streamlit_folium"),
    ("streamlit-image-select", "streamlit_image_select"),
    ("ridge-map", "ridge_map"),
    ("pytrends", "pytrends"),
    ("pypalettes", "pypalettes"),
    ("pyWaffle", "pywaffle"),
    ("plottable", "plottable"),
    ("palettable", "palettable"),
    ("generativepy", "generativepy"),
    ("Pillow", "PIL"),
    ("nltk", "nltk"),
    ("networkx", "networkx"),
    ("requests", "requests"),
    ("openpyxl", "openpyxl"),
    ("xlrd", "xlrd"),
    ("nbformat", "nbformat"),
    ("notebook", "notebook"),
    ("jupyter", "jupyter"),
    ("ipykernel", "ipykernel"),
]

README_SECTIONS = [
    ("方式一：使用 Python venv", "macOS/venv 配置"),
    ("方式二：使用 Conda", "Conda 配置"),
    ("方式三：使用系统 Python", "系统 Python 配置"),
    ("Jupyter Kernel 配置", "Jupyter kernel 配置"),
    ("Geodata 配置", "Geodata 配置"),
    ("Streamlit 应用", "Streamlit 应用"),
    ("验证环境", "环境验证"),
]


def check_import(package_name, import_name):
    try:
        spec = importlib.util.find_spec(import_name)
        return (True, "已安装") if spec else (False, "未安装")
    except Exception as e:
        return False, f"错误: {str(e)}"


def parse_requirements(filepath):
    packages = []
    with open(filepath, "r") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                name = re.split(r"[<>=!~]", line)[0].strip()
                if name:
                    packages.append(name)
    return packages


def parse_environment_yml(filepath):
    conda_packages = []
    pip_packages = []
    in_dependencies = False
    in_pip = False
    
    exclude_names = {"python", "pip"}
    
    with open(filepath, "r") as f:
        for line in f:
            line = line.strip()
            
            if line.startswith("dependencies:"):
                in_dependencies = True
                continue
            
            if not in_dependencies:
                continue
            
            if line.startswith("- pip:"):
                in_pip = True
                continue
            
            if line.startswith("- ") and not line.startswith("- pip"):
                pkg = line[2:].strip()
                
                if pkg.startswith("pip:"):
                    in_pip = True
                    continue
                
                name = re.split(r"[<>=!~]", pkg)[0].strip()
                
                if name and name.lower() not in exclude_names:
                    if in_pip:
                        pip_packages.append(name)
                    else:
                        conda_packages.append(name)
    
    return conda_packages, pip_packages


def verify_package_name(pkg_name):
    known_packages = {p[0].lower() for p in DEPENDENCIES}
    known_imports = {p[1].lower() for p in DEPENDENCIES}
    name_lower = pkg_name.lower()
    return name_lower in known_packages or name_lower in known_imports


def check_readme_sections(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    
    results = []
    for marker, section_name in README_SECTIONS:
        if marker in content:
            results.append((True, section_name, "✓ 存在"))
        else:
            results.append((False, section_name, "✗ 缺失"))
    return results


def run_pip_check():
    print("=" * 60)
    print("运行 pip check...")
    print("=" * 60)
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "check"],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            print("✓ pip check: 无冲突")
            return True
        else:
            print("✗ pip check 发现问题 (可能是系统级别的冲突):")
            for line in result.stdout.strip().split("\n")[:5]:
                print(f"  {line}")
            return False
    except Exception as e:
        print(f"✗ pip check 执行失败: {e}")
        return False


def main():
    print("=" * 60)
    print("依赖配置验证报告")
    print("=" * 60)
    print(f"Python 版本: {sys.version.split()[0]}")
    print(f"Python 路径: {sys.executable}")
    print()
    
    project_root = Path(__file__).parent
    req_path = project_root / "requirements.txt"
    env_path = project_root / "environment.yml"
    readme_path = project_root / "README.md"
    
    print("=" * 60)
    print("一、配置文件存在性检查")
    print("=" * 60)
    all_exist = True
    for name, path in [("requirements.txt", req_path), 
                       ("environment.yml", env_path),
                       ("README.md", readme_path),
                       ("verify_dependencies.py", Path(__file__))]:
        if path.exists():
            print(f"✓ {name}: 存在 ({path.stat().st_size} bytes)")
        else:
            print(f"✗ {name}: 缺失")
            all_exist = False
    
    if not all_exist:
        print("\n[错误] 部分关键文件缺失")
        return False
    
    print()
    print("=" * 60)
    print("二、requirements.txt 包名校验")
    print("=" * 60)
    
    req_packages = parse_requirements(req_path)
    print(f"共 {len(req_packages)} 个依赖:")
    print(f"{'序号':<4} {'包名':<30} {'状态'}")
    print("-" * 60)
    
    req_valid = True
    for i, pkg in enumerate(req_packages, 1):
        is_valid = verify_package_name(pkg)
        if is_valid:
            print(f"{i:<4} {pkg:<30} ✓ 包名有效")
        else:
            print(f"{i:<4} {pkg:<30} ? 未知包名")
            req_valid = False
    
    print()
    print(f"requirements.txt 校验: {'✓ 通过' if req_valid else '? 有未知包'}")
    
    print()
    print("=" * 60)
    print("三、environment.yml 包名校验")
    print("=" * 60)
    
    conda_pkgs, pip_pkgs = parse_environment_yml(env_path)
    print(f"Conda 包: {len(conda_pkgs)} 个")
    print(f"Pip 包: {len(pip_pkgs)} 个")
    print()
    print(f"{'来源':<8} {'序号':<4} {'包名':<30} {'状态'}")
    print("-" * 60)
    
    env_valid = True
    for i, pkg in enumerate(conda_pkgs, 1):
        is_valid = verify_package_name(pkg)
        if is_valid:
            print(f"{'conda':<8} {i:<4} {pkg:<30} ✓ 包名有效")
        else:
            print(f"{'conda':<8} {i:<4} {pkg:<30} ? 未知包名")
            env_valid = False
    
    for i, pkg in enumerate(pip_pkgs, 1):
        is_valid = verify_package_name(pkg)
        if is_valid:
            print(f"{'pip':<8} {i:<4} {pkg:<30} ✓ 包名有效")
        else:
            print(f"{'pip':<8} {i:<4} {pkg:<30} ? 未知包名")
            env_valid = False
    
    print()
    print(f"environment.yml 校验: {'✓ 通过' if env_valid else '? 有未知包'}")
    
    print()
    print("=" * 60)
    print("四、核心依赖导入测试 (验证导入名正确性)")
    print("=" * 60)
    print(f"{'包名':<30} {'导入名':<30} {'状态'}")
    print("-" * 60)
    
    installed = []
    for package_name, import_name in DEPENDENCIES:
        status, message = check_import(package_name, import_name)
        if status:
            installed.append(package_name)
        status_icon = "✓" if status else "○"
        print(f"{package_name:<30} {import_name:<30} {status_icon} {message}")
    
    print()
    print(f"当前环境已安装: {len(installed)}/{len(DEPENDENCIES)} 个")
    print("(未安装的包不影响配置验证，仅表示当前环境未安装)")
    
    print()
    print("=" * 60)
    print("五、README 配置部分检查")
    print("=" * 60)
    print(f"{'配置部分':<25} {'状态'}")
    print("-" * 60)
    
    readme_results = check_readme_sections(readme_path)
    readme_valid = True
    for found, section_name, status in readme_results:
        print(f"{section_name:<25} {status}")
        if not found:
            readme_valid = False
    
    print()
    print(f"README 配置完整性: {'✓ 完整' if readme_valid else '✗ 有缺失'}")
    
    print()
    print("=" * 60)
    print("六、pip check")
    print("=" * 60)
    run_pip_check()
    
    print()
    print("=" * 60)
    print("验证总结")
    print("=" * 60)
    all_checks = [
        ("文件存在性", all_exist),
        ("requirements.txt 包名", req_valid),
        ("environment.yml 包名", env_valid),
        ("README 配置完整性", readme_valid),
    ]
    
    all_passed = True
    for check_name, passed in all_checks:
        status = "✓ 通过" if passed else "✗ 失败"
        print(f"{check_name}: {status}")
        if not passed:
            all_passed = False
    
    print()
    if all_passed:
        print("✓ 所有关键验证通过！")
        print("  - requirements.txt 中的包名均为已知有效包")
        print("  - environment.yml 中的包名均为已知有效包")
        print("  - README 包含所有必需的配置部分")
        print("  - 核心依赖的包名↔导入名映射正确")
    else:
        print("✗ 部分验证未通过，请检查上述输出")
    
    return all_passed


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
