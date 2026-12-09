# Interpoint Repair Bench · 双面盲文补张工作台

[English](README.md) · [打开工作台](https://master-626.github.io/interpoint-repair-bench/demo.html) · [下载离线版](https://github.com/Master-626/interpoint-repair-bench/releases/tag/v1.0.0) · [操作实录](https://master-626.github.io/interpoint-repair-bench/#watch)

![含真实操作界面的封面](docs/media/cover.png)

读者报告的是**哪一页坏了**，装订部门需要的是**完整的哪一张纸**。若损坏页在背面，正面未损坏的内容也必须补上；若碰到奇数页小节末尾，背面要留白，不能拿下一节的第一页来凑。

本工具读取制版完成的 PEF 和返修清单，列出每张纸的卷、节、正反面、读者点名的页、应随张带上的页及原本空白的背面，再交付替换 PEF 与装订工单。不会连接打印机，也不翻译盲文。

需要 **Python 3.10+**，没有运行时第三方依赖，不需要账号或网络。支持 UTF-8 / UTF-16 的 PEF 2008-1，编码声明必须与文件字节一致；源文件上限为 16 MiB、16,000 个逻辑页。详见[输入与核验规则](docs/engine.md)。

### 先做一张真实工单

解压离线 ZIP，直接打开 **docs/demo.html** 可以试选页面。要实际生成完整替换件，用 Python 3.10+ 在解压目录执行：

```sh
python interpoint-repair-bench.pyz plan examples/workbook.pef examples/request.json --out my-review
python interpoint-repair-bench.pyz verify examples/workbook.pef examples/request.json my-review
```

打开 **my-review/index.html** 看正反面；核验通过后才把 **replacement.pef** 和 **binding-ticket.txt** 交给装订人员。源码目录下可以用 `python -m interpoint` 代替 zipapp。无需装软件包或联网。

**页码口径：** 填从 1 开始的源文件逻辑页序号，不是内容中压出的页码，也不是纸张号。显式的空白逻辑页仍有源页序号；未使用的空背没有。选了同一张纸的两面不会生成两张替换纸。

在界面重新选择后导出请求文件，再运行 `plan` 生成新工单。命令行等价方式：

```sh
python interpoint-repair-bench.pyz init-request examples/workbook.pef --pages 1 4 --out my-request.json
python interpoint-repair-bench.pyz plan examples/workbook.pef my-request.json --out another-packet
```

连续损坏页可用 **`--page-range 起始页 结束页`**，包含首尾。该选项可重复，也可与原有 `--pages` 合并。例如在源码根目录执行：

```sh
python -m interpoint init-request examples/workbook.pef --page-range 2 5 --page-range 8 9 --pages 12 --out range-request.json
python -m interpoint plan examples/workbook.pef range-request.json --out range-packet
python -m interpoint verify examples/workbook.pef range-request.json range-packet
```

上述请求为 `[2, 3, 4, 5, 8, 9, 12]`。重叠范围与重复页自动去重、排序；`--page-range 12 12` 这样的单页范围也有效。必须满足 `1 <= 起始页 <= 结束页 <= 源文件总页数`，倒序或越界会在写入前拒绝。请求文件仍是 schema 1，页码仍为整数数组。

`plan` 必须使用新目录，`init-request` 必须使用新文件；已有输出不会被覆盖。成功退出码为 **0**，参数、输入、核验或已处理的文件系统错误为 **2**。`verify` 会重读替换 PEF 并逐字节比较全部五个交接文件；缺少、增加或修改文件均会失败。浏览器中修改选择后，需要导出请求并重新执行 `plan`，不会直接改写已有工单。

源文件变更、清单版本不符或交接件被改动时，重新核对输入，不要手改哈希；保留原工单，另选新目录恢复。报告含书中点字内容，不能把它视为脱敏材料。

### 和现有排版软件的分工

[Duxbury 操作文档](https://www.duxburysystems.com/documentation/perky/win/the_menus/MENU_FILE/File_Emboss.htm)明确区分页面序号与页上编号，并提醒双面压印人员注意正反范围。[BrailleBlaster](https://www.brailleblaster.org/docs/manual/manual.php) 能转录、分卷和连接设备。本工作台处理的是它们之后的装订返修交接，不取代这些工具。[PEF](https://braillespecs.github.io/pef/pef-specification.html) 要求每节从新纸开始；不能在整本书上套一次奇偶数规则。

[原创样本、人工计算与独立校验](docs/fixtures.md) · [架构与限制](docs/architecture.md) · [发行验证](https://github.com/Master-626/interpoint-repair-bench/actions/workflows/release.yml)

### 开发验证

在源码根目录运行；安装开发工具可能需要联网，测试本身使用本地样本：

```sh
python -m pip install ruff==0.17.6 pytest==9.2.0
python -m ruff check .
python -m pytest -q
python -m unittest discover -s tests -v
python tools/build_demo.py --check
```

普通本地运行中，未安装 Playwright 或默认 Chromium 时，四项浏览器验收测试会跳过。需要执行这些测试时，先运行 `python -m pip install playwright==1.65.2` 和 `python -m playwright install chromium`，再运行 `python -m unittest discover -s tests -p "test_ui*.py" -v`。可通过环境变量 `ATLAS_BROWSER_EXE` 指定已有 Chromium。设置 `ATLAS_REQUIRE_BROWSER=1` 或 `LANE_REQUIRE_BROWSER=1` 后，浏览器缺失必须导致失败；显式路径错误、其他启动错误及界面断言失败也不会被当作跳过。

CI 在推送到 `main`、提交 pull request 和手动触发时执行。保留原有离线发行、必需浏览器和独立 PEF schema 验证，并新增 Linux/Python 3.10、Windows/Python 3.13 的 Ruff + pytest 检查。运行时不新增依赖。

完整源码包含 `RELEASE-FILES.txt` 中列出的原始媒体后，可重放并构建离线发行包：

```sh
python tools/replay_release.py
python tools/build_release.py new-edition
```

若源码附件去掉了图片或视频，核心测试与 CLI 仍可使用，但发行构建会因缺失媒体而失败；需补回原文件，不能删除清单条目来绕过检查。

没有进行实体压印试验。纸张、装订、压点效果和可触读性仍需在目标设备上打样。[MIT 许可](LICENSE)，代码和原创示例由 AI 辅助制作。

