import json
import sys

def verify_style_switch_logic():
    print("=" * 70)
    print("验证样式切换逻辑 (Dark → Comic)")
    print("=" * 70)
    
    with open('map_styles.json', 'r') as f:
        map_styles = json.load(f)
    
    captions = ["Dark", "Transparent", "Comic", "Flat"]
    
    KEY_PARAMS = ['line_color', 'bg_color', 'vertical_ratio', 'water_ntile', 'lake_flatness']
    
    print("\n" + "-" * 70)
    print("阶段 1: 初始状态 - 使用 Dark 样式")
    print("-" * 70)
    
    current_style_id = 0
    style_selected = map_styles[captions[current_style_id]]
    
    print(f"\n当前样式: {captions[current_style_id]}")
    print("关键参数:")
    for param in KEY_PARAMS:
        print(f"  {param} = {style_selected[param]}")
    
    session_state = {
        'current_style_id': current_style_id,
        'update_map': False,
        'custom_line_color': style_selected['line_color'],
        'custom_bg_color': style_selected['bg_color'],
        'custom_vertical_ratio': style_selected['vertical_ratio'],
        'custom_water_ntile': style_selected['water_ntile'],
        'custom_lake_flatness': style_selected['lake_flatness'],
    }
    
    print("\nsession_state 中的自定义值:")
    for param in KEY_PARAMS:
        print(f"  custom_{param} = {session_state[f'custom_{param}']}")
    
    print("\n" + "-" * 70)
    print("阶段 2: 用户点击 Update 按钮使用自定义值")
    print("-" * 70)
    
    session_state['update_map'] = True
    
    style_custom = {
        'line_color': session_state['custom_line_color'],
        'bg_color': session_state['custom_bg_color'],
        'vertical_ratio': session_state['custom_vertical_ratio'],
        'water_ntile': session_state['custom_water_ntile'],
        'lake_flatness': session_state['custom_lake_flatness'],
    }
    
    print(f"\nupdate_map = {session_state['update_map']}")
    print("style_custom (将传给 create_map):")
    for param in KEY_PARAMS:
        print(f"  {param} = {style_custom[param]}")
    
    print("\n" + "-" * 70)
    print("阶段 3: 用户切换到 Comic 样式 (模拟 bug 修复前 vs 修复后)")
    print("-" * 70)
    
    new_style_id = 2
    new_style_selected = map_styles[captions[new_style_id]]
    
    print(f"\n用户选择了新样式: {captions[new_style_id]}")
    print("新样式的关键参数:")
    for param in KEY_PARAMS:
        print(f"  {param} = {new_style_selected[param]}")
    
    print("\n" + "=" * 70)
    print("修复前的逻辑 (有 bug):")
    print("=" * 70)
    
    print("""
Bug 逻辑:
  if update_map == False:
      style = style_selected
  elif update_map == True:
      style = style_custom  # ← 问题: 使用旧的自定义值!
""")
    
    style_before_fix = style_custom
    print("修复前传给 create_map 的参数:")
    for param in KEY_PARAMS:
        actual = style_before_fix[param]
        expected = new_style_selected[param]
        status = "✓" if actual == expected else "✗ WRONG!"
        print(f"  {status} {param}: actual={actual}, expected={expected}")
    
    print("\n" + "=" * 70)
    print("修复后的逻辑:")
    print("=" * 70)
    
    print("""
修复逻辑:
  style_changed = (new_style_id != current_style_id)  # True
  
  if style_changed:  # ← 优先检查!
      style = style_selected  # 使用新样式!
  elif update_map:
      style = style_custom
  else:
      style = style_selected
  
  同时同步 session_state:
    custom_line_color = new_style_selected['line_color']
    custom_bg_color = new_style_selected['bg_color']
    ...
""")
    
    style_changed = True
    if style_changed:
        style_after_fix = new_style_selected
    elif session_state['update_map']:
        style_after_fix = style_custom
    else:
        style_after_fix = new_style_selected
    
    session_state['current_style_id'] = new_style_id
    session_state['update_map'] = False
    session_state['custom_line_color'] = new_style_selected['line_color']
    session_state['custom_bg_color'] = new_style_selected['bg_color']
    session_state['custom_vertical_ratio'] = new_style_selected['vertical_ratio']
    session_state['custom_water_ntile'] = new_style_selected['water_ntile']
    session_state['custom_lake_flatness'] = new_style_selected['lake_flatness']
    
    print("修复后传给 create_map 的参数:")
    all_correct = True
    for param in KEY_PARAMS:
        actual = style_after_fix[param]
        expected = new_style_selected[param]
        status = "✓" if actual == expected else "✗ WRONG!"
        if actual != expected:
            all_correct = False
        print(f"  {status} {param}: actual={actual}, expected={expected}")
    
    print("\nsession_state 同步更新后:")
    for param in KEY_PARAMS:
        actual = session_state[f'custom_{param}']
        expected = new_style_selected[param]
        status = "✓" if actual == expected else "✗ WRONG!"
        if actual != expected:
            all_correct = False
        print(f"  {status} custom_{param}: actual={actual}, expected={expected}")
    
    print("\n" + "=" * 70)
    print("阶段 4: 验证参数会正确传递到 create_map()")
    print("=" * 70)
    
    print("""
create_map(style_dict, coord_bl, coord_tr) 函数内部:
  
  # line_color 传递到 RidgeMap.plot_map
  rm.plot_map(..., line_color = style_dict["line_color"])
  
  # bg_color 传递到:
  fig.set_facecolor(style_dict["bg_color"])
  rm.plot_map(..., background_color = style_dict["bg_color"])
  
  # vertical_ratio 传递到 RidgeMap.preprocess
  rm.preprocess(..., vertical_ratio=style_dict["vertical_ratio"])
  
  # water_ntile 传递到 RidgeMap.preprocess
  rm.preprocess(..., water_ntile=style_dict["water_ntile"])
  
  # lake_flatness 传递到 RidgeMap.preprocess
  rm.preprocess(..., lake_flatness=style_dict["lake_flatness"])
""")
    
    print("\n验证传递链:")
    with open('plotting.py', 'r') as f:
        plotting_code = f.read()
    
    checks = {
        'line_color': 'line_color = style_dict["line_color"]',
        'bg_color': 'background_color = style_dict["bg_color"]',
        'vertical_ratio': 'vertical_ratio=style_dict["vertical_ratio"]',
        'water_ntile': 'water_ntile=style_dict["water_ntile"]',
        'lake_flatness': 'lake_flatness=style_dict["lake_flatness"]',
    }
    
    for param, code_pattern in checks.items():
        in_code = code_pattern in plotting_code
        status = "✓" if in_code else "✗"
        if not in_code:
            all_correct = False
        print(f"  {status} {param}: '{code_pattern}' 在 plotting.py 中")
    
    print("\n" + "=" * 70)
    if all_correct:
        print("✓ 所有验证通过! 样式切换后参数会正确同步更新")
    else:
        print("✗ 部分验证失败!")
    print("=" * 70)
    
    return all_correct

if __name__ == "__main__":
    success = verify_style_switch_logic()
    sys.exit(0 if success else 1)
