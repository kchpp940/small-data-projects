# 运行报告

生成时间: 2026-05-13 16:13:18

## 运行模式

- 模式: 示例数据模式（fallback - 真实数据不可用）

## 依赖状态

- Python 依赖: ✅ 满足
- 真实 Shapefile: ❌ 缺失
- 真实 Fishnet: ❌ 缺失

## 真实数据缺失原因

1. 未找到 geodata 根目录。请创建 config.cfg 配置 geodata.path，或在 ~/geodata/ 放置数据

## 执行结果

- Notebook 执行: ✅ 成功
- 生成文件数: 4

### 生成的文件:

- sample_data_run.py
- gyms_in_london.png
- sports_by_borough.png
- fishnet_analysis.png

## Fallback 说明

由于真实数据不可用，本次运行使用了示例数据模式。
示例数据模式使用模拟的最小 GeoDataFrame 和 OSM 样例数据，
用于验证分析流程和图表生成逻辑。

## 必需真实数据说明

### 1. 人口数据 Excel
- 路径: /Users/pkcha/small-data-projects/2023/2310-sport-pitches/ukpopestimatesmid2021on2021geographyfinal.xls
- 状态: 已包含在项目中

### 2. London Borough Shapefile
- 预期路径:
  - config.cfg 中 geodata.path 指定的路径
  - ~/geodata/london-shapefiles/London_Borough_Excluding_MHW.shp
  - <repo_root>/geodata/london-shapefiles/London_Borough_Excluding_MHW.shp
- 来源: https://data.london.gov.uk/dataset/statistical-gis-boundary-files-london

### 3. Fishnet 网格数据
- 预期文件:
  - london-2000-2000.geojson
  - london-1000-1000.geojson
- 预期目录: <geodata_root>/fishnets/

### 4. OSM Overpass API
- 用途: 实时获取运动场地数据
- 端点: http://overpass-api.de/api/interpreter
- 注意: 可能受网络或 API 限流影响
