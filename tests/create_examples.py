"""只生成虚构的演示资料。"""
from pathlib import Path
import pymupdf
from docx import Document

OUT = Path(__file__).resolve().parents[1] / "examples"


def main():
    pdf = pymupdf.open()
    for lines in [
        ["云梭 X7  飞控数据管理手册", "01    日志归档", "本手册仅供模拟演示，设备与流程均为虚构。",
         "每次台架测试结束后，由测试员导出飞控日志。",
         "日志文件名由设备编号、日期和测试批次组成。",
         "原始飞控日志在项目资料库中保留 90 天。"],
        ["云梭 X7  飞控数据管理手册", "02    数据同步异常",
         "故障码 E17 表示日志同步队列已满。",
         "工单应提交给数据平台组，并附上批次号和错误截图。",
         "该故障的工单优先级为 P2。"]]:
        page = pdf.new_page()
        for i, line in enumerate(lines):
            page.insert_text((50, 84 + 42 * i), line, fontname="china-s",
                             fontsize=21 if i < 2 else 13, color=(0.08, 0.22, 0.46))
    pdf.save(str(OUT / "云梭 X7 数据手册.pdf"))
    pdf.close()
    word = Document()
    word.add_heading("技术文件管理规范（模拟）", 0)
    word.add_paragraph("新版技术文档发布前，需由研发负责人和质量负责人共同审批。")
    word.add_paragraph("审批完成后由文控专员上传归档，旧版标记为已作废。")
    row = word.add_table(rows=1, cols=2).rows[0]
    row.cells[0].text, row.cells[1].text = "文档复审周期", "每 6 个月一次"
    word.save(OUT / "技术文件管理规范.docx")
    (OUT / "培训与报修记录.txt").write_text(
        "企业服务台 · 模拟记录\n新员工培训安排在每周三下午两点，地点为星河会议室。"
        "入职培训材料请向人力资源部领取。\n\n"
        "设备报修记录 WX-021\n标签打印机无法正常出纸，维护员更换了进纸滚轮。"
        "维修后连续打印 30 张标签，验收通过。", encoding="utf-8")


if __name__ == "__main__":
    main()
