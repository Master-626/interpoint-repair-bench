# Interpoint Repair Bench · 双面盲文补张工作台

[English](README.md) · [打开工作台](https://master-626.github.io/interpoint-repair-bench/demo.html) · [下载离线版](https://github.com/Master-626/interpoint-repair-bench/releases/tag/v1.0.0) · [操作实录](https://master-626.github.io/interpoint-repair-bench/#watch)

![含真实操作界面的封面](docs/media/cover.png)

读者报告的是**哪一页坏了**，装订部门需要的是**完整的哪一张纸**。若损坏页在背面，正面未损坏的内容也必须补上；若碰到奇数页小节末尾，背面要留白，不能拿下一节的第一页来凑。

本工具读取制版完成的 PEF 和返修清单，列出每张纸的卷、节、正反面、读者点名的页、应随张带上的页及原本空白的背面，再交付替换 PEF 与装订工单。不会连接打印机，也不翻译盲文。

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

源文件变更、清单版本不符或交接件被改动时，重新核对输入，不要手改哈希；保留原工单，另选新目录恢复。报告含书中点字内容，不能把它视为脱敏材料。

### 和现有排版软件的分工

[Duxbury 操作文档](https://www.duxburysystems.com/documentation/perky/win/the_menus/MENU_FILE/File_Emboss.htm)明确区分页面序号与页上编号，并提醒双面压印人员注意正反范围。[BrailleBlaster](https://www.brailleblaster.org/docs/manual/manual.php) 能转录、分卷和连接设备。本工作台处理的是它们之后的装订返修交接，不取代这些工具。[PEF](https://braillespecs.github.io/pef/pef-specification.html) 要求每节从新纸开始；不能在整本书上套一次奇偶数规则。

[原创样本、人工计算与独立校验](docs/fixtures.md) · [架构与限制](docs/architecture.md) · [发行验证](https://github.com/Master-626/interpoint-repair-bench/actions/workflows/release.yml)

```sh
python -m unittest discover -s tests -v
python tools/replay_release.py
python tools/build_release.py new-edition
```

没有进行实体压印试验。纸张、装订、压点效果和可触读性仍需在目标设备上打样。[MIT 许可](LICENSE)，代码和原创示例由 AI 辅助制作。

