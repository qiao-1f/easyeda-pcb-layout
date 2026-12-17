# AT32F415 双层板运行实测与检查点

本文记录 2026-12-14 的静态文件检查和 2026-12-17 的 live EDA 检查。每项标明读取来源和结论边界。静态文件对象计数不等于 DRC 或制造验收；2026-12-17 的 DRC 数值只对应当日活动 PCB1 快照。

## 工程和输入来源

- 安装客户端：嘉立创 EDA 专业版 `4.1.126.e878aa07`，安装目录 `D:/嘉立创/lceda-pro`。依据安装目录 `resources/app/package.json` 和 `version`。PCB 文档头的 `editVersion` 为 `4.1.126`。
- 工程：`D:/eda-projects/at32f415-learning/13968943A-AT32F415学习板.eprj3`。
- 当前 PCB：`D:/eda-projects/at32f415-learning/pcb/PCB1.epcb2`。读取时文件为 `1,505,375` 字节，最后修改时间为 `2026-12-14 09:39:30`，SHA-256 为 `63AC4601A3743A7758493BDC4036850624B0FF087E72FCFC35E0F6D4EF26068F`。
- 原理图工程源：`sch/Schematic1/P2.esch2`（`COMPONENT` 记录 40、`WIRE` 记录 119）与 `P3.esch2`（`COMPONENT` 记录 29、`WIRE` 记录 101）。文件修改日期均为 2026-12-13。
- 本任务提到的附件名 `SCH_Schematic1_2026-12-13.pdf` 未在工程目录和已检查的下载目录中找到。工程内的 `参考原理图.pdf` 是单页图，标题栏日期显示 2026-11-02，不能证明它与指定附件同版。没有将该 PDF 当成当前网络权威，也没有改原理图。
- 操作前完整工程副本位于 `D:/eda-projects/at32f415-learning/backup-before-routing-20261214-1656/`，包含备份清单。

## 从当前已保存 PCB 读取的数据

以下均为当前 `PCB1.epcb2` 顶层记录解析计数，未调用编辑器 DRC。

| 对象 | 读取值 | 说明 |
|---|---:|---|
| `COMPONENT` | 65 | PCB 内的器件记录数；与原理图记录数如何对应还须排除框图/非上板符号、DNP 和机械符号后逐位号比对 |
| `NET` | 47 | 46 个有名称网络，另有 1 个空名记录。空名按 `(none)` 伪网络/NC 归桶核验，不可当作真实铜网 |
| `PAD_NET` | 231 | 焊盘网络映射记录数 |
| `LINE` | 752 | 可解析为网络导线的对象；546 条在 TOP，206 条在 BOTTOM |
| `VIA` | 54 | 可解析的通孔对象 |
| `POUR` | 2 | `POUR1` 和 `POUR2`，均为 GND，分别位于 layer 1/2 |
| `POURED` | 4 | 4 个对象含非空 `pourFill`，总计读取到 178 个填充路径条目 |
| `TEARDROP` | 285 记录 | 281 条记录的载荷可解析；不得从计数推断每个焊盘都正确或 DRC 通过 |
| 线宽字段 | 7.87: 486 条；19.69: 265 条；9.84: 1 条 | 文件中原始值。未通过 4.1.126 的格式/API 查询确认其显示单位和规则继承，不用这些原始值声称设计规则已按毫米固化 |
| 线路锁定字段 | 752 条均为 `locked=false` | 当前文件没有锁定的网络线段 |

网络记录包含 `USB_D+`、`USB_D-`、`CANH`、`CANL`、`PA13`、`PA14`、`OSC_IN`、`OSC_OUT`、`+3V3`、`+5V`、`GND` 等名称。该集合只证明这些网络记录存在，不证明网表完全匹配、网络已布通或电气行为正确。

当前文件的默认规则记录中可读到 layer 1 线宽字段 `stroMin=5`、`stroDef=10`、`stroMax=100`，以及安全间距记录字段 `4.0157` 和 `5.9843`。记录的规则 `unit` 为 `mm`，但本次未能从运行中的 EDA 格式/API 文档校验这些字段的单位换算和规则选择优先级。因此不把它们换算成“0.20 mm 已设置”；现有默认规则不能作为已固化用户目标规则的证据。当前 `RULE_SELECTOR` 仅看到给 GND 选择 `COPPER` 规则。

## 历史 DRC 与算法布线实验

此节数据取自工程内既有检查点 `05-PCB检查点-晶振已布自动布线失败.md`、`06-算法布线实测与USB朝向修正.md`，以及本仓库的 `routing-failure-and-freerouting.md` 和 `pcb-finishing-gui.md`。这些是此前操作记录，不代表当前文件刚运行过 DRC。

- 2026-12-14 的早期关键网络实验中，QFN `U6` 为 32 脚、0.5 mm 间距。10 mil 网格 BFS 约 40 秒布出 OSC、USB D±、CANH/L 与 PA13/PA14 共 16 段关键连接，但仍记录约 47 条 `Safe Spacing` 违规，集中在 `U6` 和 `USB1` 周边。
- 历史布线策略对照记录：同层为主、6 个过孔约 47 条间距违规；14 个过孔约 61 条；12 个过孔约 96 条。记录来自不同布线实验，不能解释为单变量严格对照，也不能证明“换层单独导致”全部差异。
- 更晚的算法全板布线记录为 751 条线、54 个过孔，历史 DRC 分类为 250 条间距问题与 71 条连接性问题。之后保存的当前文件为 752 条线、54 个过孔。**当前 DRC 仍未知**，不能把历史 250/71 当成当前结果。
- 早期另有中间检查点记录 78 条线、9 个过孔、约 60 条间距提示和约 198 条连接性提示；这是更早的中间板状态，不能与 751/54 或当前 752/54 混用。
- `U6` 四边垂直外引 30–45 mil 是这块 QFN32、0.5 mm pitch 板的经验建议。它不是所有 QFN、所有封装焊盘或所有制造规则的普遍尺寸要求。

从现有记录只能得出算法布通不等于 DRC 通过。将密集区布局、换层、净距参数列为优先排查项是**故障诊断建议**，而不是已证实的唯一根因。

## 本次 EDA 桥接与未完成项

- 按随客户端安装的 `easyeda-cli` 检测脚本运行安装检测，识别到版本 `4.1.126.e878aa07`。`--help` 探测在 20 秒超时后返回 `CLI usable=false`。
- 直接 CLI `doctor` 读取返回 `connected=false`。尝试 `open --path ... --headless true` 返回 `SPAWN_OWNER_FAILED`，原因是 `C:/Windows/System32/wbem/WMIC.exe` 不存在。
- 本次没有可用 EDA 会话，未能查询当前飞线/DRC，也未能执行原生 DSN 导出、SES 导入、设计规则写入、清线或重新布局。未从文件系统找到本次工程的 DSN、SES、Gerber、钻孔、BOM 或坐标交付文件。
- 已存在的两个 GND `POUR` 记录和四个非空 `POURED` 记录是当前文件证据；填充的来源、连接质量、隔离岛、热焊盘和 DRC 状态没有通过本次 live GUI/API 复核。不得在此基础上宣布 GUI 收尾或当前 DRC 通过。

## 明确标注的后续建议

- **建议，未在本次工程完成**：恢复可访问的 4.1.126 GUI/CLI 会话后，先导出当前网络与 DRC 分类；保留工程备份，再清理失败路由。
- **建议，未在本次工程完成**：给 `U6` 四边预留按实际焊盘尺寸与净距设计的垂直扇出通道；手工走 OSC、USB D±、CANH/L、SWD 和主电源，确认间距后锁定这些线段，再导出 DSN 给 Freerouting。
- **建议，未在本次工程完成**：按 EDA 官方 DSN/SES 菜单流程导出 DSN、运行 Freerouting、导入 SES。当前会话既未生成 DSN，也未运行 Freerouting；不得声称完成外部布线。
- **建议，未在本次工程完成**：单独统计 `Safe Spacing`/`Other Spacing` 与 `No Connection`/连接性错误。先使必需网络和制造间距满足已配置规则，再复核 GND 填充、丝印、输出文件和 C1–C18。

参考：[嘉立创 EDA DSN/SES 操作说明](https://prodocs.lceda.cn/cn/pcb/export-auto-router-dsn/index.html)。该官方说明记载软件支持通过菜单导出 DSN、导入 SES；这不代表该路径已在本次会话实际运行。

## 2026-12-17 live EDA 后续实测

- 工程 UUID：`cf0454fd4ea7fed3adf1c7734c98ce8810e69237265da4abeb6d2b68cd6b8766`，与任务指定值相同。工程友好名称为 `13968943A-AT32F415学习板`。
- 客户端版本：`4.1.126.e878aa07`。复用既有用户会话 `3c364fca-2cdc-4b36-93cc-7b749ec31c32`，`origin=user`、`headless=false`。`getCurrentDocumentInfo()` 返回 `documentType=3`、PCB UUID `20071d65fe9f5a87` 和对应 `tabId`；`getCurrentPcbInfo()` 返回 `PCB1`，所属工程 UUID 一致。
- 当前 API 统计：`pcb_PrimitiveComponent.getAll()` 返回 65 个器件；`pcb_Net.getAllNets()` 返回 46 个网络；`pcb_Document.getRatlines()` 分页合计 42 条飞线。
- 通过 `pcb_Drc.checkDetailed({ includeGroups: true })` 运行 DRC，返回 `state=failed`、`totalCount=331`、`failedItems=0`。逐项按 `errorType` 统计为 `Safe Spacing` 250、`Other Spacing` 10、`No Connection` 71。`failedItems=0` 表示未报告检查失败规则，不表示零违规。飞线数与 DRC 的 `No Connection` 项数定义不同，不能互相代替。
- 通过 `pcb_ManufactureData.getDsnFile('AT32F415-PCB1')` 导出真实 DSN，并从返回的 File 文本保存到 `D:/eda-projects/at32f415-learning/tmp-routing/AT32F415-PCB1.dsn`。文件大小 118,434 字节，SHA-256 `B98C95DE72EEF17A525CECD38D59C804E5B2B4B7BBD9D249AA2137B583C0F5EE`。
- 使用 `Get-Command java,freerouting` 检查当前 PowerShell 命令解析，均未发现对应命令。本次没有运行 Freerouting，也没有生成 SES 或导回布线。
- 已在 `D:/eda-projects/at32f415-learning/backup-before-layout-routing-20261217-123638/` 创建第二份完整目录备份。94 个源文件与副本逐项共享读取 SHA-256 匹配；清单为 `SHA256-MANIFEST.csv`。此前的 `backup-before-routing-20261214-1656/` 保留。
- 检查点：`D:/eda-projects/at32f415-learning/08-checkpoint-20261217-identity-backup.md` 与 `09-checkpoint-20261217-live-drc.md`。
- 本次没有移动器件、改规则、清除布线或保存 PCB。DRC 已运行但返回 331 项违规。关键网络没有出现在飞线摘要中，只能作为未断连线索，仍要以当前 DRC 和网表逐项验收。
- 已验证检测脚本中的 `Invoke-Cli` 可调用现有用户会话。此前直接 `ProcessStartInfo.Start()` 在目标可执行文件和目录均存在时仍抛出 Win32Exception `The system cannot find the file specified`；具体本机启动环境原因未查明。应优先复用检测脚本函数，不将该失败推广成 CLI 损坏。

## 2026-12-17 尚未完成

- 布局、设计规则修改、关键网络锁定、Freerouting 布线与 SES 导入均未完成。
- 当前活动 DRC 为 `Safe Spacing=250`、`Other Spacing=10`、`No Connection=71`，验收失败。尚未完成对象级根因归类和逐项修复。
- 未执行 GUI 原生铺铜、孤岛/热焊盘检查、泪滴、GND 缝合孔或最终 DRC。
- 未导出 Gerber、钻孔、BOM、坐标或生产预览。
