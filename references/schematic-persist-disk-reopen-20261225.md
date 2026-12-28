# 原理图按参考 PDF 复刻与硬盘落盘重开验收实测（CC2530 学习板，2026-12-25）

本文记录一次“参考官方 `原理图.pdf` 复刻 `.eprj2` 单页原理图”的实测结论与验收门禁。目标客户端为嘉立创EDA专业版 `lceda-pro`（v4.1.x CLI + 画布/Source API 混用），仅针对**原理图**；全程未打开、未修改、未导出 PCB。

## 1. 为什么不能只看内存态或单次 DRC=0

旧版返工曾出现三重失真：

1. 用 Source API 写导线/矩形或删除属性后，内存与当次导出 PDF 看似正常，但用户从硬盘重新打开 `.eprj2` 只剩散件、分区框和标签。
2. `sch_PrimitiveWire.create` 参数顺序传错或线宽/颜色传默认值时，导线在画布存在但导出 PDF 呈发丝灰线或粗黑棒。
3. `createNetLabel` 返回 falsy 被误统计为“创建失败 63 次”，实际标签已全部建好；或把非 netflag 组件数（含 1 个 `type:'sheet'` 图框 = 70）误当成器件数门禁。

因此**唯一可信交付口径**是：

> 画布修改 → 显式 `sch_Document.save()` + `waitForAllDocsConsistent` + `waitForPersistReady` → `session close --session <sid> --destroy` 关闭会话 → 全新会话从目标硬盘路径重新 `open` → 只读核对原生网表、NC、C 号、导线组、分区框、零悬空标签与原生 DRC → **从该重开会话导出 PDF/BOM/DRC** → 人工 Read 导出 PDF 整页与局部高清图。

交付正式目录前先在 Temp 副本全过；正式文件覆盖后，还要再从**正式路径**做一次上述全新会话重开验收并导出正式 PDF/BOM/DRC。

## 2. 各接口实测有效写法与坑（本版客户端实测）

| 对象 | 实测有效做法 | 坑与反例 |
| --- | --- | --- |
| 导线写盘与连通 | 画布 `sch_PrimitiveWire.create(line, undefined, '#008700', 2, 0)`（5 参，顺序为 `line, net, color, lineWidth, lineType`）可写盘并在 `--destroy` 重开存活。T 接并入既有 WIRE 组并在落点自动打断、渲染 junction | 同网络多段折线若未首尾相接而分属不同 WIRE 组则不连通（以 WIRE 组模型为准）；`lineWidth:1` 导出 PDF 变成设备像素发丝线（PDF 笔画 width=None，放大仍 1px），`lineWidth:2` 对应约 1.44pt 明确绿线 |
| 器件移动 | 画布 `sch_PrimitiveComponent.modify(pid, {x, y, rotation: dr, mirror: false})` 重开有效；移动后用 `sch_SourcePin.getGeometry` 读实时脚坐标再布线 | 不要用未验证的旧静态预测脚位替代移动后回读 |
| 旧孤儿标签/电源符号清理 | Stage A 用 Source `sch_Document.getElementsInRegion` 查 `types:['NetLabel','NetFlag']`，区分类型分别调 `sch_SourcePrimitiveAttribute.removeNetLabel` 与 `sch_SourcePrimitiveComponent.removeNetFlag`，之后**只**做 Source `waitForPersistReady`（不调画布 `sch_Document.save()`），再 `--destroy` | 画布 `sch_PrimitiveAttribute.delete` 对属性图元是空操作；若 Source 删除后调画布 save，画布快照会把已删标签写回 |
| 网络标签 | 画布 `sch_PrimitiveAttribute.createNetLabel(x, y, net)`（3 参，`x,y` 必须在导线上），用 `modify(id, {rotation: ...})` 调角度；验收时过滤 `key:'Name'` 且父图元为导线 ID（父引用兼容 `parentPrimitiveId || parent`） | 其返回值可能为 falsy，**禁止按返回值真假统计成败**；坐标不在导线上会产生悬空蓝标签 |
| 电源/地符号 | 画布 `sch_PrimitiveComponent.createNetFlag('Ground'|'Power', net, x, y, 0, false)`，再用 `getGeometry` 读实时 `pin0`，`modify` 把符号引脚精确移到挂点 | 本实测 `rot:0` 符号图形在引脚上方；若符号引脚落在下方短桩终点，图形会向上压回横线。优先直接挂官方原挂点 `p0` 或器件引脚端点，减少多余短桩 |
| 分区框与标题 | 画布 `sch_PrimitivePolygon.create([x1,y1,x2,y1,...,x1,y1] 闭合数组, '#000000', 'none', 2, 0)` 建实线框；`sch_PrimitiveText.modify` 移现有分区标题 | 标题栏文字属于 sheet 图元，不要当普通 Text 删除或移动 |
| NC | 画线/标签/电源符号完成并先走一次画布 save 屏障后，用 Source `sch_SourcePin.setNoConnect({...identity, primitiveId, pinId, noConnect: true})` 写入 NC，最后只调 Source `waitForPersistReady`（不再画布 save） | 先写 NC 再做画布 save 可能被画布快照覆盖；裸引脚坐标重合既触发 `OVERLAPPIN`，也会被判空网/影响 NC 统计 |
| WIRE Name 网标独立字号与角度 | 安装版实测可用 `sch_PrimitiveAttribute.modify(id, {fontSize: 6.8, rotation: 90, x, y})` 只改指定 WIRE 上的网标显示；`fontSize` 与画布单位相同（0.01 inch，100=1 inch）。未单独设置时回读为 `null`，不是 0；默认渲染约等效字号 10。90° 时属性 x/y 是锚点而非字框中心，文字框从锚点向负 x、正 y 展开；目标框中心不能直接写入属性。 | 实测默认 PDF 字框高约 9.86；显式 13.33 会比默认大约 1/3，6.7 约为默认的 2/3。改字号后字框尺寸和碰撞余量都会变，必须保存、销毁会话、从盘重开并重测；不要把离线目标框中心或宽度直接当作属性 x/y/fontSize。只写授权字段，`fontName/bold/alignMode` 的继承状态不要顺手写实。 |

## 3. 引脚重合与栅格对齐

- 跨器件两个引脚坐标重合会触发原生 DRC `OVERLAPPIN`（fatalError），即使同网也可能在原生网表里变成空网 `''`；不能把“裸脚重合”当作可靠互连。必须显式画导线连接，并对冲突小器件做小步长（如 ±10 单位）平移去重，去重后重读 `pinPos` 再规划导线。
- 导线端点、折点、标签挂点吸附到 5 单位栅格并确认落在线上，可显著减少 `NETOBJECTONGRID` 警告（本案例第 2 轮起原生 DRC 即降至 0）。

## 4. 原生 BOM 导出空值的兜底

本案例 Stage C 中编辑器原生 BOM 导出接口返回 `null`（落盘 xlsx 仅 4 字节、csv 仅 206 字节）；后续复测又出现接口返回 truthy File、但 `arrayBuffer()` 实际为字面量 `null`（xlsx 仍为 4 字节）而 CSV 只有表头的情况。处理办法：不能只看接口是否返回对象，必须检查导出 xlsx 是否为有效 zip、大小、CSV 表头与数据行数；无效时从**同一重开会话原生网表** `components[*].props`（`Designator, Value, Manufacturer Part, Supplier Footprint, LCSC Part Name, Supplier Part, JLCPCB Part Class`）生成与原工程表头一致的 `BOM.csv` 与合法 OOXML `BOM.xlsx`，并逐位号核对 C 号与金标准（本案例 69 项位号映射 0 差异，其中 65 个非空 C 号）。生成后还需用 `openpyxl`/CSV 读回验证 70 行×7 列（1 行表头 + 69 行器件明细）。

## 4.1 属性 ID 与数组顺序不是稳定的验收身份

把同一个 `.eprj2` 复制到新路径或部署到正式路径后，重新打开可能生成新的 `projectId`。本案例正式路径重开时，160 个组件和 169 个 WIRE 的对象 ID 与候选一致，但 4298 条属性中有 1299 条的易变属性 ID 发生变化，属性数组的返回顺序也变了；原生网表、器件数组、导线数组、分区数组及剔除 `id` 后的属性完整记录多重集则完全一致。

因此：

- 禁止把属性数组按返回下标逐项 `zip` 后下结论，也不能拿易变属性 ID 作为跨副本身份；否则会把重排/重新编号误报为几百条属性被修改。
- 属性白名单比较应以稳定父对象 ID、`key`、`value`、可见性和显示字段组成完整记录，按多重集比较；对获准改动的少数对象再单独核对精确的新旧值。组件、导线、分区仍逐对象比较其几何和原生网表。
- 候选副本和正式路径重开要各验一次。正式路径上的差异若仅是易变属性 ID 和数组顺序，记录为“语义等价”，不要写成“原生属性未变”或忽略验证。

## 5. 本案例最终验收数据（硬盘重开态）

- 工程：`D:\eda-projects\CC2530学习板_盲画测试\CC2530学习板_盲画测试.eprj2`
- 原理图/图页：`Schematic1 / P1`，器件 69 个、引脚行 223 行；28 个命名网络 + 16 个匿名组与金标准逐成员一致（差异 0），NC 17/17。
- 重开态图元：169 个 WIRE 组、13 个分区 Polygon、90 个 netflag；信号标签属性 63 个、悬空 0 个。
- 原生 DRC：**0** 条。
- 旧工程 SHA 与备份：覆盖前备份原 19:50 版本到 `backup/before_official_rework_*`；覆盖后核对正式 `.eprj2` 与已验证 Temp 文件 SHA-256 完全一致，再从 D 盘正式路径全新会话重开复验一次。
