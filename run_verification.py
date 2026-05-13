#!/usr/bin/env python3
"""
轻量级数据分析子项目验证脚本

用法:
    python run_verification.py                    # 运行所有验证套件
    python run_verification.py --project london_cycling  # 只运行指定项目
    python run_verification.py --verbose          # 详细输出
    python run_verification.py --export results.json  # 导出结果到 JSON
    python run_verification.py --list             # 列出所有可用的验证套件
"""

import sys
import argparse
from pathlib import Path

project_root = Path(__file__).parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from verification import create_verifier, VERIFICATION_SUITES


def parse_args():
    parser = argparse.ArgumentParser(
        description="数据分析子项目验证脚本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--project", "-p",
        type=str,
        help="只运行指定的项目验证套件",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="详细输出模式",
    )
    parser.add_argument(
        "--export", "-e",
        type=str,
        help="将验证结果导出到指定 JSON 文件",
    )
    parser.add_argument(
        "--list", "-l",
        action="store_true",
        help="列出所有可用的验证套件",
    )
    return parser.parse_args()


def list_suites():
    print("\n" + "=" * 70)
    print("📋 可用的验证套件")
    print("=" * 70)
    
    for key, config in VERIFICATION_SUITES.items():
        print(f"\n🔹 {key}")
        print(f"   名称: {config['name']}")
        print(f"   路径: {config['path']}")
        print(f"   Notebooks: {', '.join(config.get('notebooks', [])) or '无'}")
        if config.get('optional_packages'):
            print(f"   可选依赖: {', '.join(config['optional_packages'])}")
    
    print("\n" + "=" * 70)


def main():
    args = parse_args()
    
    if args.list:
        list_suites()
        return 0
    
    print("\n" + "=" * 70)
    print("🔬 数据分析子项目验证系统")
    print(f"   项目根目录: {project_root}")
    print("=" * 70)
    
    verifier = create_verifier(root_path=project_root)
    
    if not verifier.suites:
        print("\n❌ 没有找到可用的验证套件")
        return 1
    
    if args.project:
        if args.project not in verifier.suites:
            print(f"\n❌ 未找到验证套件: {args.project}")
            list_suites()
            return 1
        result = verifier.run_single(args.project, verbose=args.verbose)
        exit_code = 0 if result and result.all_passed else 1
    else:
        verifier.run_all(verbose=args.verbose)
        exit_code = verifier.get_exit_code()
    
    if args.export:
        export_path = Path(args.export)
        if not export_path.is_absolute():
            export_path = project_root / export_path
        verifier.export_json(export_path)
    
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
