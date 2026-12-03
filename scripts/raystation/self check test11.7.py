# -*- coding: utf-8 -*-
"""
Plan Check GUI for RayStation
Copyright holder: Research and Development Center, Shanghai Proton and Heavy Ion Center
Software contributors: Ying Xing; Shuran Yang; Yinxiangzi Sheng
License status: BSD-3-Clause; see LICENSE.
SPDX-License-Identifier: BSD-3-Clause
TPS source revision: 11.7
Original header version: 1.1
Original header date: 2025-10-30
Public package version: 0.1.0
"""
import clr
clr.AddReference('System.Windows.Forms')
clr.AddReference('System.Drawing')

from System.Windows.Forms import (
    Application, Form, Label, ComboBox, Button, CheckBox, TableLayoutPanel,
    DockStyle, AnchorStyles, FormBorderStyle, FormStartPosition,
    Padding, RowStyle, ColumnStyle, SizeType, AutoSizeMode, Panel, Screen,
    Cursors, TextBox, FolderBrowserDialog, DialogResult, 
    MessageBox, MessageBoxButtons, MessageBoxIcon
)
from System.Drawing import Size, Font, FontStyle, ContentAlignment, Color, Point, SolidBrush

from System import Environment, IO, DateTime
from System.Environment import SpecialFolder

from connect import get_current

import re
import codecs
import math

import sys
reload(sys)
sys.setdefaultencoding('utf-8')  # 仅适用于 IronPython


# ============ Print Export Dialog (English UI) ============
class PrintExportDialog(Form):
    def __init__(self, default_base_dir):
        Form.__init__(self)
        self.Text = "Export Settings"
        self.StartPosition = FormStartPosition.CenterParent
        self.ClientSize = Size(520, 180)
        self.MinimizeBox = False
        self.MaximizeBox = False

        # --- Operator ID ---
        lbl_id = Label()
        lbl_id.Text = "Operator ID:"
        lbl_id.Location = Point(16, 20)
        lbl_id.Size = Size(90, 24)
        self.Controls.Add(lbl_id)

        self.txt_id = TextBox()
        self.txt_id.Location = Point(110, 18)
        self.txt_id.Size = Size(380, 24)
        self.txt_id.Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right
        self.txt_id.TextChanged += self.onTextChanged   # 输入变化时启用/禁用 Confirm
        self.Controls.Add(self.txt_id)

        # --- Save path ---
        lbl_path = Label()
        lbl_path.Text = "Save path:"
        lbl_path.Location = Point(16, 64)
        lbl_path.Size = Size(90, 24)
        self.Controls.Add(lbl_path)

        self.txt_path = TextBox()
        self.txt_path.Location = Point(110, 62)
        self.txt_path.Size = Size(300, 24)
        self.txt_path.Text = default_base_dir
        self.txt_path.Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right
        self.Controls.Add(self.txt_path)

        btn_browse = Button()
        btn_browse.Text = "Browse..."
        btn_browse.Location = Point(420, 60)
        btn_browse.Size = Size(70, 28)
        btn_browse.Anchor = AnchorStyles.Top | AnchorStyles.Right
        btn_browse.Click += self.onBrowse
        self.Controls.Add(btn_browse)

        # --- Buttons container (bottom panel) ---
        self.btn_panel = Panel()
        self.btn_panel.Height = 40
        self.btn_panel.Width  = self.ClientSize.Width
        self.btn_panel.Left   = 0
        self.btn_panel.Top    = 118
        self.btn_panel.Anchor = AnchorStyles.Bottom | AnchorStyles.Left | AnchorStyles.Right
        self.Controls.Add(self.btn_panel)

        self.btn_ok = Button()
        self.btn_ok.Text = "Confirm"
        self.btn_ok.Size = Size(100, 30)
        self.btn_ok.Enabled = True         # 初始禁用，待输入非空启用
        self.btn_ok.Click += self.onOK
        self.btn_panel.Controls.Add(self.btn_ok)

        self.btn_cancel = Button()
        self.btn_cancel.Text = "Cancel"
        self.btn_cancel.Size = Size(100, 30)
        self.btn_cancel.Click += self.onCancel
        self.btn_panel.Controls.Add(self.btn_cancel)

        # 两个按钮只保留 Bottom 锚点（靠容器居中）
        self.btn_ok.Anchor    = AnchorStyles.Bottom
        self.btn_cancel.Anchor = AnchorStyles.Bottom

        # 初次居中
        self.centerButtons()
        # 窗口大小变化时保持居中
        self.SizeChanged += self.onSizeChanged

        # 回车=Confirm，Esc=Cancel（可选）
        self.AcceptButton = self.btn_ok
        self.CancelButton = self.btn_cancel

    # --- layout helpers ---
    def centerButtons(self):
        gap   = 16  # 两按钮间距
        total = self.btn_ok.Width + gap + self.btn_cancel.Width
        x0 = max(0, (self.btn_panel.Width - total) // 2)
        y  = max(0, (self.btn_panel.Height - self.btn_ok.Height) // 2)
        self.btn_ok.Left      = x0
        self.btn_ok.Top       = y
        self.btn_cancel.Left  = x0 + self.btn_ok.Width + gap
        self.btn_cancel.Top   = y

    def onSizeChanged(self, sender, e):
        self.centerButtons()

    # --- UI handlers ---
    def onBrowse(self, sender, e):
        dlg = FolderBrowserDialog()
        dlg.Description = "Select folder to save report"
        if self.txt_path.Text:
            dlg.SelectedPath = self.txt_path.Text
        if dlg.ShowDialog() == DialogResult.OK:
            self.txt_path.Text = dlg.SelectedPath

    def onTextChanged(self, sender, e):
        self.btn_ok.Enabled = True

    def onOK(self, sender, e):
        self.DialogResult = DialogResult.OK
        self.Close()


    def onCancel(self, sender, e):
        self.DialogResult = DialogResult.Cancel
        self.Close()

    # --- properties ---
    @property
    def OperatorID(self):
        return (self.txt_id.Text or "").strip()

    @property
    def SaveDir(self):
        return (self.txt_path.Text or "").strip()
    
# ============ Main Plan Check Window ============
class PlanCheckWindow(Form):
    def __init__(self):
        # —— 窗口基础设置 ——
        self.Text = "Initial Physics Plan Review Support"
        # self.Size = Size(1200, 1000)
        self.StartPosition = FormStartPosition.CenterScreen
        self.FormBorderStyle = FormBorderStyle.FixedDialog
        self.MaximizeBox = False
        self.MinimizeBox = False

        # 字体
        font_title = Font("Arial", 14, FontStyle.Bold)
        font_normal = Font("Arial", 10, FontStyle.Regular)
        font_bold = Font("Arial", 10, FontStyle.Bold)

        # —— 主布局 —— 三行：标题、Plan 区、Info 区
        layout = TableLayoutPanel()
        layout.Dock = DockStyle.Fill
        layout.ColumnCount = 6
        layout.RowCount = 3
        layout.Padding = Padding(10)
        layout.RowStyles.Clear()
        layout.RowStyles.Add(RowStyle(SizeType.Absolute, 30))
        layout.RowStyles.Add(RowStyle(SizeType.Absolute, 40))
        layout.RowStyles.Add(RowStyle(SizeType.Percent, 100))
        layout.ColumnStyles.Add(ColumnStyle(SizeType.Absolute, 90))   # "Select Plan:" label
        layout.ColumnStyles.Add(ColumnStyle(SizeType.Absolute, 150))  # Plan combobox
        layout.ColumnStyles.Add(ColumnStyle(SizeType.Absolute, 130))  # "Select BeamSet:" label
        layout.ColumnStyles.Add(ColumnStyle(SizeType.Absolute, 150))  # BeamSet combobox
        layout.ColumnStyles.Add(ColumnStyle(SizeType.Absolute, 200))   # ✅ ROI simplify checkbox
        layout.ColumnStyles.Add(ColumnStyle(SizeType.Percent, 100))   # 按钮区

        self.layout = layout
        self.Controls.Add(layout)

        # —— Row 0: 标题 ——
        titleLabel = Label()
        titleLabel.Text      = "Initial Physics Plan Review Support"
        titleLabel.Font      = font_title
        titleLabel.AutoSize  = False                     # 先关闭自动尺寸
        titleLabel.Dock      = DockStyle.Fill            # 拉满整个单元格
        titleLabel.TextAlign = ContentAlignment.MiddleCenter  # 文本居中
        layout.Controls.Add(titleLabel, 0, 0)
        layout.SetColumnSpan(titleLabel, 6)               # 跨六列

        # —— Row 1: Plan / BeamSet 选择 + 按钮 ——
        planLabel = Label()
        planLabel.Text      = "Select Plan:"
        planLabel.Font      = font_bold
        planLabel.AutoSize  = False                       # 关闭自动收缩
        planLabel.Dock      = DockStyle.Fill              # 拉满所在单元格
        planLabel.TextAlign = ContentAlignment.MiddleRight # 文字在控件里垂直水平居中
        layout.Controls.Add(planLabel, 0, 1)

        self.planComboBox = ComboBox()
        self.planComboBox.Width = 140
        self.planComboBox.Font = font_normal
        self.planComboBox.Anchor = AnchorStyles.Left
        # 当 Plan 改变时刷新 BeamSet 列表
        self.planComboBox.SelectedIndexChanged += self.onPlanChanged
        layout.Controls.Add(self.planComboBox, 1, 1)

        beamSetLabel = Label()
        beamSetLabel.Text      = "Select BeamSet:"
        beamSetLabel.Font      = font_bold
        beamSetLabel.AutoSize  = False
        beamSetLabel.Dock      = DockStyle.Fill
        beamSetLabel.TextAlign = ContentAlignment.MiddleRight
        layout.Controls.Add(beamSetLabel, 2, 1)

        self.beamSetComboBox = ComboBox()
        self.beamSetComboBox.Width = 140
        self.beamSetComboBox.Font = font_normal
        self.beamSetComboBox.Anchor = AnchorStyles.Left
        layout.Controls.Add(self.beamSetComboBox, 3, 1)

        # === ROI simplify 可选检查 Checkbox（靠左，属于选择区）===
        self.chk_roi_simplify = CheckBox()
        self.chk_roi_simplify.Text = "Enable ROI Simplification Check"
        self.chk_roi_simplify.Checked = False      # 默认不勾选
        self.chk_roi_simplify.AutoSize = True
        self.chk_roi_simplify.Anchor = AnchorStyles.Left
        self.chk_roi_simplify.Margin = Padding(5, 8, 0, 0)

        layout.Controls.Add(self.chk_roi_simplify, 4, 1)


        buttonPanel = TableLayoutPanel()
        buttonPanel.ColumnCount = 3
        buttonPanel.RowCount = 1
        buttonPanel.AutoSize = True
        buttonPanel.Dock = DockStyle.Right

        self.checkButton = Button()
        self.checkButton.Text = "Check"
        self.checkButton.Width = 80
        self.checkButton.Height = 30
        self.checkButton.Font = font_normal
        self.checkButton.Click += self.onCheckClicked
        buttonPanel.Controls.Add(self.checkButton, 0, 0)

        self.printButton = Button()
        self.printButton.Text = "Print"
        self.printButton.Width = 80
        self.printButton.Height = 30
        self.printButton.Font = font_normal
        self._manualCheckPairs = []
        self.printButton.Enabled = False   # 默认不可点击
        self.printButton.Click += self.onPrintClicked
        buttonPanel.Controls.Add(self.printButton, 1, 0)

        layout.Controls.Add(buttonPanel, 5, 1)

        # —— Row 2: PatientInfo 面板 —— 第三、四列用于三角和勾选框
        self.row2Container = Panel()
        self.row2Container.Dock = DockStyle.Fill
        self.row2Container.Margin = Padding(0)
        self.row2Container.AutoScroll = False

        layout.Controls.Add(self.row2Container, 0, 2)
        layout.SetColumnSpan(self.row2Container, 6)

        # 实际内容的 TableLayoutPanel
        self.patientInfoPanel = TableLayoutPanel()
        self.patientInfoPanel.ColumnCount = 6
        self.patientInfoPanel.RowCount = 4
        self.patientInfoPanel.Dock = DockStyle.Top
        self.patientInfoPanel.AutoSize = True
        self.patientInfoPanel.AutoSizeMode = AutoSizeMode.GrowAndShrink

        # 列：标签 / 值 / 三角 / 复选
        self.patientInfoPanel.ColumnStyles.Clear()
        self.patientInfoPanel.ColumnStyles.Add(ColumnStyle(SizeType.AutoSize))
        self.patientInfoPanel.ColumnStyles.Add(ColumnStyle(SizeType.Percent, 100))
        for _ in range(4):
            self.patientInfoPanel.ColumnStyles.Add(ColumnStyle(SizeType.AutoSize))

        # 滚动区域：装 patientInfoPanel
        self.scrollPanel = Panel()
        self.scrollPanel.Dock = DockStyle.Fill
        self.scrollPanel.AutoScroll = True
        self.scrollPanel.Margin = Padding(0)
        self.scrollPanel.Controls.Add(self.patientInfoPanel)

        # 清空旧行样式
        self.patientInfoPanel.RowStyles.Clear()
        # 根据要显示的行数动态添加
        for _ in range(4):
            self.patientInfoPanel.RowStyles.Add(RowStyle(SizeType.AutoSize))

        # 行 → 颜色 的映射；渲染前要清空
        self._rowBgMap = {}  # {row_index: Color}

        # 绑定 TableLayoutPanel 的 CellPaint 事件（只画我们标记的行）
        def _pinfo_cell_paint(sender, e):
            # e.Row / e.Column / e.CellBounds / e.Graphics
            bg = self._rowBgMap.get(e.Row, None)
            if bg is not None:
                brush = SolidBrush(bg)
                try:
                    e.Graphics.FillRectangle(brush, e.CellBounds)
                finally:
                    brush.Dispose()

        # 挂事件（IronPython 里直接 += 函数对象）
        self.patientInfoPanel.CellPaint += _pinfo_cell_paint
        # 保存引用，防止被 GC
        self._pinfo_cell_paint = _pinfo_cell_paint


        self.FillPlans()

        # === 固定两种窗高：点击前（矮），点击后（高） ===
        self.initial_size  = Size(1200, 150)    # 点击前的高度
        self.expanded_size = Size(1200, 1000)   # 点击后的高度
        self.Size = self.initial_size
        self.MinimumSize = self.initial_size    # 可选：避免被系统挤回去

        # === Busy Overlay（忙碌遮罩）===
        # 顶部提示条（默认隐藏）
        self.busyBanner = Panel()
        self.busyBanner.Dock = DockStyle.Top
        self.busyBanner.Height = 52
        # 你也可以换成你喜欢的颜色
        self.busyBanner.BackColor = Color.FromArgb(255, 245, 245, 245)
        self.busyBanner.Visible = False
        self.busyBanner.Margin = Padding(0)
        self.busyBanner.Padding = Padding(12, 8, 12, 8)

        lbl = Label()
        lbl.Text = "Processing..."
        lbl.AutoSize = False
        lbl.Dock = DockStyle.Fill
        lbl.TextAlign = ContentAlignment.MiddleCenter
        lbl.Font = Font("Arial", 14, FontStyle.Bold)  # 字体更大
        self.busyBanner.Controls.Add(lbl)
        self.busyLabel = lbl  # 后面动态改字用

        # 下面是你的滚动区
        self.scrollPanel.Dock = DockStyle.Fill
        self.row2Container.Controls.Add(self.scrollPanel)
        self.row2Container.Controls.Add(self.busyBanner)

        # —— 仅用于 Beam 行的底色（其它地方保持默认，不改） ——
        self.BEAM_ROW_COLORS = [
            Color.FromArgb(255, 250, 240),  # 浅米白
            Color.FromArgb(245, 245, 255),  # 淡蓝紫
            Color.FromArgb(240, 255, 255),  # 淡青
            Color.FromArgb(250, 255, 240),  # 浅绿
        ]

        self._suppressMasterSync = False

    # --- busy overlay helpers ---

    def show_busy(self, msg=u"Processing..."):
        """
        显示半透明遮罩，覆盖整个主窗口。
        适用于长时间任务时防止用户误操作。
        """

        panel = getattr(self, "busyPanel", None)
        if panel is None:
            # 初始化遮罩 Panel
            panel = Panel()
            panel.Name = "busyPanel"
            panel.BackColor = Color.FromArgb(128, 0, 0, 0)  # 半透明黑
            panel.Dock = DockStyle.Fill
            panel.Visible = False

            # 提示 Label
            lbl = Label()
            lbl.Name = "busyLabel"
            lbl.Font = Font("Arial", 14, FontStyle.Bold)
            lbl.ForeColor = Color.White
            lbl.TextAlign = ContentAlignment.MiddleCenter
            lbl.Dock = DockStyle.Fill

            panel.Controls.Add(lbl)
            self.Controls.Add(panel)
            self.busyPanel = panel
            self.busyLabel = lbl

        # 更新文字并显示
        self.busyLabel.Text = msg
        self.busyPanel.Dock = DockStyle.Fill
        self.busyPanel.BringToFront()
        self.busyPanel.Visible = True

        # 等待光标显示
        self.UseWaitCursor = True
        Application.DoEvents()  # 刷新界面立即显示遮罩


    def hide_busy(self):
        """隐藏遮罩并恢复光标"""

        if hasattr(self, "busyPanel") and self.busyPanel:
            self.busyPanel.Visible = False
        self.UseWaitCursor = False
        Application.DoEvents()  # 刷新恢复界面


    def FillPlans(self):
        case = get_current("Case")
        self.planComboBox.Items.Clear()
        if case is None:
            # 没有 Case 的时候顺便清空 BeamSet
            if getattr(self, "beamSetComboBox", None) is not None:
                self.beamSetComboBox.Items.Clear()
            return

        # === Try to get currently opened Plan ===
        current_plan_name = None
        try:
            current_plan = get_current("Plan")
            current_plan_name = getattr(current_plan, "Name", None)
        except:
            current_plan_name = None

        selected_index = -1
        idx = 0

        for plan in case.TreatmentPlans:
            self.planComboBox.Items.Add(plan.Name)

            # Prefer current opened Plan if available
            if current_plan_name and plan.Name == current_plan_name:
                selected_index = idx

            idx += 1

        if self.planComboBox.Items.Count:
            # If no current Plan is available or matched, fall back to the first Plan.
            if selected_index < 0:
                selected_index = 0

            # This will trigger SelectedIndexChanged and then FillBeamSets().
            self.planComboBox.SelectedIndex = selected_index
        else:
            if getattr(self, "beamSetComboBox", None) is not None:
                self.beamSetComboBox.Items.Clear()


    def FillBeamSets(self):
            """根据当前选中的 Plan 填充 BeamSet 下拉框"""
            if getattr(self, "beamSetComboBox", None) is None:
                return

            self.beamSetComboBox.Items.Clear()

            case = get_current("Case")
            if case is None:
                return

            if not self.planComboBox.SelectedItem:
                return

            selected_name = str(self.planComboBox.SelectedItem)

            # 找到对应的 Plan
            plan = None
            for p in case.TreatmentPlans:
                if p.Name == selected_name:
                    plan = p
                    break
            if plan is None:
                return

            # 一个小工具函数，安全遍历 .NET 集合
            def _iter_or_array(coll):
                if coll is None:
                    return
                try:
                    for x in coll:
                        yield x
                    return
                except:
                    pass
                if hasattr(coll, "ToArray"):
                    try:
                        for x in coll.ToArray():
                            yield x
                        return
                    except:
                        pass
                return

            def _bs_display_name(bs):
                if bs is None:
                    return u""
                name = getattr(bs, "DicomPlanLabel", None)
                if name:
                    return name
                return getattr(bs, "Name", u"")

            # === Try to get currently opened BeamSet ===
            current_bs_display_name = None
            try:
                current_bs = get_current("BeamSet")
                current_bs_display_name = _bs_display_name(current_bs)
            except:
                current_bs_display_name = None

            selected_index = -1
            idx = 0

            # 填充 BeamSet 名称：优先用 DicomPlanLabel，空时退回 Name
            for bs in _iter_or_array(plan.BeamSets):
                name = _bs_display_name(bs)
                if name:
                    self.beamSetComboBox.Items.Add(name)

                    # Prefer current opened BeamSet if it belongs to this selected Plan.
                    if current_bs_display_name and name == current_bs_display_name:
                        selected_index = idx

                    idx += 1

            if self.beamSetComboBox.Items.Count:
                # If no current BeamSet is available or matched, fall back to the first BeamSet.
                if selected_index < 0:
                    selected_index = 0

                self.beamSetComboBox.SelectedIndex = selected_index


    def onPlanChanged(self, sender, e):
            """当 Plan 改变时刷新 BeamSet 列表"""
            try:
                self.FillBeamSets()
            except Exception:
                # 防止事件里抛异常把 UI 弄死，简单吞掉就好
                pass

    
    # --- filename sanitizer ---
    def _sanitize_filename(self, s):
        if not s:
            return u""
        bad = set(IO.Path.GetInvalidFileNameChars())
        return u"".join(ch if ch not in bad else u"_" for ch in unicode(s))

    # --- freeze export context once per screen build ---
    def _freeze_export_context(self, patient, plan_info_rows):
        """
        从 patient 对象与 Plan 信息的 rows 中提取导出所需的元信息，并缓存到实例变量。
        不改变 UI，只是“记住”本次屏幕所对应的病人/计划上下文，供 onPrintClicked 使用。
        """
        # 1) PatientID（来自对象，最可靠）
        pid_raw = getattr(patient, "PatientID", None) or "UnknownID"
        self._export_patient_id = self._sanitize_filename(pid_raw)

        # 可选：也记一下 Patient Name 以便写入 CSV metadata
        self._export_patient_name = getattr(patient, "Name", "") or ""

        # 2) Plan Name / Label：不改你 get_plan_info 的接口，直接从 rows 里找
        plan_label = None
        try:
            # plan_info_rows 形如 [("Plan Name:", <val>, ...), ...]
            for row in plan_info_rows or []:
                if not row: 
                    continue
                label = row[0] if len(row) > 0 else u""
                value = row[1] if len(row) > 1 else u""
                if isinstance(label, basestring) and label.strip().lower().startswith("plan name"):
                    plan_label = unicode(value) if value is not None else None
                    break
        except:
            pass
        self._export_plan_label = self._sanitize_filename(plan_label or u"UnknownPlan")

    def _auto_from_status_icon(self, status_ctrl):
        """
        直接读取 Status 栏的 Label.Text 来判断自动判别结果：
        ✔ (U+2714) -> PASS
        ✖ (U+274C / U+2716) -> FAIL
        ⚠ (U+26A0) -> WARN
        读不到或为空则返回空串 ""。
        """
        def _txt(ctrl):
            try:
                return unicode(getattr(ctrl, "Text", u"") or u"").strip()
            except:
                return u""

        s = _txt(status_ctrl)
        if not s:
            # 兜底：有些字体渲染可能异常，可选再用颜色判断（不强依赖）
            try:
                col = status_ctrl.ForeColor

                if col.ToArgb() == Color.Green.ToArgb():
                    return "PASS"
                if col.ToArgb() == Color.Red.ToArgb():
                    return "FAIL"
                if col.ToArgb() == Color.Gold.ToArgb():
                    return "WARN"
            except:
                pass
            return u""

        if (u"\u2714" in s) or (u"✔" in s):
            return "PASS"
        if (u"\u274C" in s) or (u"\u2716" in s) or (u"✖" in s):
            return "FAIL"
        if (u"\u26A0" in s) or (u"⚠" in s):
            return "WARN"
        return u""

    def get_basic_info(self, patient):
        patient_name = ("Patient Name:",  patient.Name if patient.Name else "N/A", None, True, None)
        patient_id = ("Patient ID:", patient.PatientID if patient.PatientID else "N/A", None, True, None)
        gender = ("Patient Gender:", patient.Gender if hasattr(patient, 'Gender') and patient.Gender else "N/A", None, True, None)
        dob = ("Date of Birth:", patient.DateOfBirth.ToShortDateString() if hasattr(patient, 'DateOfBirth') 
                                and patient.DateOfBirth else "N/A", None, True, None)

        return [
            patient_name, patient_id, gender, dob
        ]

    def get_plan_info(self, case):
        """返回 Plan Information 模块需要展示的条目"""
        # 1) 从 combobox 取选中的 Plan 名称
        selected_name = str(self.planComboBox.SelectedItem)

        # 2) 在 case.TreatmentPlans 里按 Name 找到对应的 Plan 对象
        plan = None
        for p in case.TreatmentPlans:
            if p.Name == selected_name:
                plan = p
                break
        if plan is None:
            # 如果意外没找到，就返回一个占位行
            return [("Plan Name:", "Not found", None, False, None)], False, False
        
        #----Plan Name----
        plan_name = ("Plan Name:", plan.Name, (lambda name=plan.Name: name.startswith("Ray")),  False,
             lambda lbl, val, passed: "Plan name must start with 'Ray'" if not passed else "")
        

        # ----CT Name and Date----
        # Use the currently selected BeamSet to get the planning CT.
        # In routine use, all BeamSets under one plan usually share the same CT,
        # but this keeps the code consistent with the BeamSet selected in the GUI.

        def _iter_or_array(coll):
            if coll is None:
                return
            try:
                for x in coll:
                    yield x
                return
            except:
                pass
            if hasattr(coll, "ToArray"):
                try:
                    for x in coll.ToArray():
                        yield x
                    return
                except:
                    pass
            return

        def _bs_display_name(bs):
            name = getattr(bs, "DicomPlanLabel", None)
            if name:
                return name
            return getattr(bs, "Name", "")

        selected_bs_name = None
        if getattr(self, "beamSetComboBox", None) is not None and self.beamSetComboBox.SelectedItem:
            selected_bs_name = str(self.beamSetComboBox.SelectedItem)

        bs_for_ct = None
        if selected_bs_name:
            for cand in _iter_or_array(plan.BeamSets):
                if _bs_display_name(cand) == selected_bs_name:
                    bs_for_ct = cand
                    break

        # Fallback: first BeamSet, mainly for unexpected UI states
        if bs_for_ct is None:
            try:
                for cand in _iter_or_array(plan.BeamSets):
                    bs_for_ct = cand
                    break
            except:
                bs_for_ct = None

        ct = bs_for_ct.GetPlanningExamination()
        data = ct.GetAcquisitionDataFromDicom()
        struct_set = case.PatientModel.StructureSets[ct.Name]

        def _dicom_tag_value(exam, group, element):
            """
            Read stored DICOM tag value from RayStation.
            group / element should be hexadecimal integers.
            Example: KVP = (0x0018, 0x0060)
            """
            try:
                d = exam.GetStoredDicomTagValueForVerification(Group=group, Element=element)
            except:
                try:
                    d = exam.GetStoredDicomTagValueForVerification(group, element)
                except:
                    return u""

            if d is None:
                return u""

            # Expected: Dictionary[str, str] with Description and Value
            try:
                if hasattr(d, "ContainsKey"):
                    for key in [u"Value", u"value", u"TagValue", u"StoredValue"]:
                        if d.ContainsKey(key):
                            v = d[key]
                            return unicode(v).strip() if v is not None else u""
            except:
                pass

            # Fallback: concatenate non-description fields
            vals = []
            try:
                for k in d.Keys:
                    ks = unicode(k).strip().lower()
                    if ks in [u"description", u"name"]:
                        continue
                    v = d[k]
                    if v is not None:
                        vals.append(unicode(v))
            except:
                pass

            return u" | ".join(vals).strip()

        def _parse_float_list(s):
            """
            Extract all numeric values from a DICOM value string.
            Works for values like '0.976\\0.976' or '512'.
            """
            if not s:
                return []
            try:
                txt = unicode(s)
                nums = re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", txt)
                return [float(x) for x in nums]
            except:
                return []

        # SeriesModule
        series_module = data["SeriesModule"] if data.ContainsKey("SeriesModule") else None

        # Series Description
        if series_module and series_module.ContainsKey("SeriesDescription"):
            series_desc = series_module["SeriesDescription"]
        else:
            series_desc = "N/A"

        # Series DateTime
        series_date = u"N/A"
        if series_module and series_module.ContainsKey("SeriesDateTime"):
            dt = series_module["SeriesDateTime"]
            if dt:
                try:
                    series_date = dt.ToString("yyyy-MM-dd HH:mm:ss")
                except:
                    series_date = unicode(dt)

        ct_name = ("CT Name:", series_desc, None, True, None)
        ct_date = ("CT Date:", series_date, None, True, None)

        # ---- CT FOV / KVP / Kernel checks ----
        # Requirements:
        #   1) CT FOV must be 500 mm. If not, auto FAIL.
        #   2) CT KVP must be 120. If not, auto FAIL.
        #   3) CT Kernel displays the raw Convolution Kernel value.
        #      Site matching:
        #         H&N         -> D30s or Qr40s
        #         Thorax/body -> B30f or Br38f
        #      If mismatched or site cannot be classified, manual judgment is required.

        EXPECTED_CT_FOV_MM = 500.0
        EXPECTED_CT_KVP = 120.0

        # FOV may have small floating-point differences from Rows/Columns/PixelSpacing.
        CT_FOV_TOL_MM = 0.5

        # KVP should essentially be exactly 120.
        CT_KVP_TOL = 1e-3

        def _first_float(s):
            vals = _parse_float_list(s)
            return vals[0] if vals else None

        def _is_close(v, target, tol):
            try:
                return abs(float(v) - float(target)) <= float(tol)
            except:
                return False

        def _safe_unicode(x):
            try:
                return unicode(x) if x is not None else u""
            except:
                try:
                    return str(x) if x is not None else u""
                except:
                    return u""

        def _get_study_description_as_protocol():
            """
            Use StudyDescription as protocol name, consistent with the current RayStation display
            and the existing CT-IMS logic in this script.
            """
            try:
                study_module = data["StudyModule"] if data.ContainsKey("StudyModule") else None
                if study_module and study_module.ContainsKey("StudyDescription"):
                    v = study_module["StudyDescription"]
                    if v:
                        return _safe_unicode(v)
            except:
                pass
            return u""

        # ---- Read DICOM values ----
        ct_kvp_raw    = _dicom_tag_value(ct, 0x0018, 0x0060)  # KVP
        ct_kernel_raw = _dicom_tag_value(ct, 0x0018, 0x1210)  # Convolution Kernel

        recon_diameter_raw = _dicom_tag_value(ct, 0x0018, 0x1100)  # Reconstruction Diameter
        rows_raw           = _dicom_tag_value(ct, 0x0028, 0x0010)  # Rows
        cols_raw           = _dicom_tag_value(ct, 0x0028, 0x0011)  # Columns
        pixel_spacing_raw  = _dicom_tag_value(ct, 0x0028, 0x0030)  # Pixel Spacing

        study_description_raw = _get_study_description_as_protocol()

        # ---- CT FOV check ----
        fov_x_mm = None
        fov_y_mm = None
        recon_diameter_num = _first_float(recon_diameter_raw)

        fov_text = u"N/A"
        fov_source = u"N/A"

        try:
            rows_vals = _parse_float_list(rows_raw)
            cols_vals = _parse_float_list(cols_raw)
            ps_vals   = _parse_float_list(pixel_spacing_raw)

            if rows_vals and cols_vals and len(ps_vals) >= 2:
                rows = int(rows_vals[0])
                cols = int(cols_vals[0])

                # DICOM PixelSpacing = row spacing, column spacing, usually in mm
                row_spacing_mm = ps_vals[0]
                col_spacing_mm = ps_vals[1]

                fov_y_mm = rows * row_spacing_mm
                fov_x_mm = cols * col_spacing_mm

                # If x/y FOV are equal, display only one number, e.g. "500".
                # If they are unexpectedly different, keep both values for visibility.
                if abs(fov_x_mm - fov_y_mm) <= CT_FOV_TOL_MM:
                    fov_text = u"{:.0f}".format(fov_x_mm)
                else:
                    fov_text = u"{:.0f} x {:.0f}".format(fov_x_mm, fov_y_mm)

                fov_source = u"Rows/Cols/PixelSpacing"

            elif recon_diameter_num is not None:
                fov_text = u"{:.0f}".format(recon_diameter_num)
                fov_source = u"Reconstruction Diameter"

        except Exception as e:
            fov_text = u"CALC_ERROR: {}".format(unicode(e))
            fov_source = u"Error"

        def _ct_fov_auto(x=fov_x_mm, y=fov_y_mm, rd=recon_diameter_num):
            # Prefer calculated image-plane FOV.
            if x is not None and y is not None:
                return (
                    _is_close(x, EXPECTED_CT_FOV_MM, CT_FOV_TOL_MM) and
                    _is_close(y, EXPECTED_CT_FOV_MM, CT_FOV_TOL_MM)
                )

            # Fallback to Reconstruction Diameter.
            if rd is not None:
                return _is_close(rd, EXPECTED_CT_FOV_MM, CT_FOV_TOL_MM)

            return False

        def _ct_fov_prompt(lbl, val, passed, x=fov_x_mm, y=fov_y_mm, rd=recon_diameter_num, src=fov_source):
            if passed:
                return u""
            if x is not None and y is not None:
                return u"CT FOV must be 500 mm x 500 mm. Current FOV: {:.3f} mm x {:.3f} mm. Source: {}.".format(
                    x, y, src
                )
            if rd is not None:
                return u"CT FOV must be 500 mm. Current Reconstruction Diameter: {:.3f} mm.".format(rd)
            return u"CT FOV cannot be calculated or read. Expected FOV: 500 mm."

        ct_fov = (
            u"CT FOV (mm):",
            fov_text,
            _ct_fov_auto,
            False,
            _ct_fov_prompt
        )

        # ---- CT KVP check ----
        ct_kvp_num = _first_float(ct_kvp_raw)

        def _ct_kvp_auto(v=ct_kvp_num):
            return (v is not None) and _is_close(v, EXPECTED_CT_KVP, CT_KVP_TOL)

        def _ct_kvp_prompt(lbl, val, passed, v=ct_kvp_num):
            if passed:
                return u""
            if v is None:
                return u"CT KVP cannot be read. Expected KVP: 120."
            return u"CT KVP must be 120. Current KVP: {:.3f}.".format(v)

        ct_kvp = (
            u"CT KVP:",
            ct_kvp_raw if ct_kvp_raw else u"N/A",
            _ct_kvp_auto,
            False,
            _ct_kvp_prompt
        )

        # ---- CT Kernel display + protocol/site mapping check ----
        kernel_raw = _safe_unicode(ct_kernel_raw).strip()
        kernel_norm = kernel_raw.lower()

        # Protocol here means StudyDescription, consistent with RayStation display / existing CT-IMS logic.
        protocol_text = _safe_unicode(study_description_raw)
        series_text = _safe_unicode(series_desc)

        combined_raw = u"{} {}".format(protocol_text, series_text).lower()
        combined_compact = re.sub(r"[^a-z0-9]+", u"", combined_raw)
        combined_token = re.sub(r"[^a-z0-9]+", u" ", combined_raw)
        combined_token = re.sub(r"\s+", u" ", combined_token).strip()

        def _has_headneck_text(raw_text, compact_text, token_text):
            return (
                u"headneck" in compact_text or
                u"headandneck" in compact_text or
                re.search(r"h\s*&\s*n", raw_text) or
                re.search(r"\bhn\b", token_text) or
                re.search(r"\bhead\s*neck\b", token_text) or
                re.search(r"\bhead\s*and\s*neck\b", token_text)
            )

        def _has_non_headneck_site_text(compact_text, token_text):
            """
            Clearly non-headneck sites.
            Add more keywords here if your department later confirms more body-site rules.
            """
            return (
                u"thorax" in compact_text or
                u"chest" in compact_text or
                u"body" in compact_text or
                u"abd" in compact_text or
                u"abdomen" in compact_text or
                u"pelvis" in compact_text or
                u"abdpelvis" in compact_text or
                re.search(r"\bthorax\b", token_text) or
                re.search(r"\bbody\b", token_text) or
                re.search(r"\bchest\b", token_text) or
                re.search(r"\babd\b", token_text) or
                re.search(r"\babdomen\b", token_text) or
                re.search(r"\bpelvis\b", token_text)
            )

        def _has_d30s_text(compact_text):
            return u"d30s" in compact_text

        def _has_qr40s_text(compact_text):
            return u"qr40s" in compact_text

        def _has_b30f_text(compact_text):
            return u"b30f" in compact_text

        def _has_br38f_text(compact_text):
            return u"br38f" in compact_text

        has_headneck = _has_headneck_text(combined_raw, combined_compact, combined_token)
        has_non_headneck_site = _has_non_headneck_site_text(combined_compact, combined_token)

        protocol_has_head_kernel = (
            _has_d30s_text(combined_compact) or
            _has_qr40s_text(combined_compact)
        )
        protocol_has_body_kernel = (
            _has_b30f_text(combined_compact) or
            _has_br38f_text(combined_compact)
        )

        expected_kernel = None          # Display text for prompts
        expected_kernel_values = None   # Normalized acceptable kernel values
        kernel_rule_source = u""

        # Rule 1: Clear headneck expects D30s or Qr40s.
        if has_headneck:
            expected_kernel = u"D30s/Qr40s"
            expected_kernel_values = [u"d30s", u"qr40s"]
            if protocol_has_head_kernel:
                kernel_rule_source = u"Explicit protocol/site rule: HeadNeck + D30s/Qr40s"
            else:
                kernel_rule_source = u"Site-based rule: HeadNeck -> D30s/Qr40s"

        # Rule 2: Clear non-headneck site expects B30f or Br38f.
        elif has_non_headneck_site:
            expected_kernel = u"B30f/Br38f"
            expected_kernel_values = [u"b30f", u"br38f"]
            if protocol_has_body_kernel:
                kernel_rule_source = u"Explicit protocol/site rule: non-HeadNeck + B30f/Br38f"
            else:
                kernel_rule_source = u"Site-based rule: non-HeadNeck -> B30f/Br38f"

        # Rule 3: Cannot classify site. Do not default to body kernel.
        else:
            expected_kernel = None
            expected_kernel_values = None
            kernel_rule_source = u"Site cannot be classified; manual judgment required"

        allowed_kernel = kernel_norm in [u"d30s", u"qr40s", u"b30f", u"br38f"]

        if expected_kernel_values is not None:
            kernel_passed = allowed_kernel and (kernel_norm in expected_kernel_values)
        else:
            # Completely unknown site: do not auto pass.
            kernel_passed = False

        # Requirement: display raw kernel only.
        kernel_value_text = kernel_raw if kernel_raw else u"N/A"

        def _ct_kernel_auto(p=kernel_passed):
            return p

        def _ct_kernel_prompt(
            lbl,
            val,
            passed,
            kernel=kernel_raw,
            expected=expected_kernel,
            rule_source=kernel_rule_source,
            protocol=protocol_text,
            series=series_text,
            allowed=allowed_kernel
        ):
            if passed:
                if u"Explicit" in rule_source:
                    return u"Matched: {} | Description='{}'.".format(
                        kernel if kernel else u"N/A",
                        protocol if protocol else u"(empty)"
                    )

                return u"Matched: {} | {}.".format(
                    kernel if kernel else u"N/A",
                    u"H&N->D30s/Qr40s" if expected == u"D30s/Qr40s" else u"non-H&N->B30f/Br38f"
                )

            if not kernel:
                return (
                    u"CT Convolution Kernel cannot be read.\n"
                    u"Rule: {}.\n"
                    u"StudyDescription: {}\n"
                    u"SeriesDescription: {}\n"
                    u"Please judge manually."
                ).format(
                    rule_source,
                    protocol if protocol else u"(empty)",
                    series if series else u"(empty)"
                )

            if expected is None:
                return (
                    u"CT site cannot be classified from StudyDescription/SeriesDescription.\n"
                    u"Current Kernel: {}.\n"
                    u"Rule: {}.\n"
                    u"StudyDescription: {}\n"
                    u"SeriesDescription: {}\n"
                    u"Please judge manually."
                ).format(
                    kernel,
                    rule_source,
                    protocol if protocol else u"(empty)",
                    series if series else u"(empty)"
                )

            if not allowed:
                return (
                    u"CT Kernel should be D30s/Qr40s or B30f/Br38f.\n"
                    u"Expected Kernel: {}.\n"
                    u"Current Kernel: {}.\n"
                    u"Rule: {}.\n"
                    u"StudyDescription: {}\n"
                    u"SeriesDescription: {}\n"
                    u"Please judge manually."
                ).format(
                    expected,
                    kernel,
                    rule_source,
                    protocol if protocol else u"(empty)",
                    series if series else u"(empty)"
                )

            return (
                u"Kernel mismatch.\n"
                u"Expected Kernel: {}.\n"
                u"Current Kernel: {}.\n"
                u"Rule: {}.\n"
                u"StudyDescription: {}\n"
                u"SeriesDescription: {}\n"
                u"Please judge manually."
            ).format(
                expected,
                kernel,
                rule_source,
                protocol if protocol else u"(empty)",
                series if series else u"(empty)"
            )

        ct_kernel = (
            u"CT Kernel:",
            kernel_value_text,
            _ct_kernel_auto,
            True,
            _ct_kernel_prompt
        )

        #----POI----
        pv_names = []
        laser_names = []
        for pg in struct_set.PoiGeometries:    
            if pg.OfPoi.Type == "Isocenter" and pg.Point is not None:
                pv_names.append(pg.OfPoi.Name)
            elif pg.OfPoi.Type == "LocalizationPoint" and pg.Point is not None:
                laser_names.append(pg.OfPoi.Name)

        has_laser_str = "Exists" if laser_names else "Does not exist"
        has_pv_str = "Exists" if pv_names else "Does not exist"

        laser_points  = ("Laser Points:", has_laser_str, lambda: has_laser_str == "Exists", False, 
                      lambda lbl, val, passed: "Laser points must exist in the CT examination" if not passed else "")

        pv_points  = ("PV Points:", has_pv_str, lambda: has_pv_str == "Exists", False, 
                      lambda lbl, val, passed: "PV points must exist in the CT examination" if not passed else "")
        
        info = [
            plan_name,
            ct_name, ct_date,

            ct_fov,
            ct_kvp,
            ct_kernel,

            laser_points, pv_points
        ]

        if pv_names:
            pv_list = ", ".join(pv_names)
            info.append(("PV Points' Name:", pv_list, None, True, None))

        #----CT-IMS----
        equip = data["EquipmentModule"] if data.ContainsKey("EquipmentModule") else None
        series = data["SeriesModule"]    if data.ContainsKey("SeriesModule")    else None
        study  = data["StudyModule"]     if data.ContainsKey("StudyModule")     else None

        # Station Name (0008,1010)
        station_name = equip["StationName"] if (equip and equip.ContainsKey("StationName")) else u""

        # Protocol Name (0018,1030) —— 通常在 
        protocol_name_raw = study["StudyDescription"] if (study and study.ContainsKey("StudyDescription")) else u""
        # 新增：防止 None 传进正则
        if not protocol_name_raw:
            protocol_name_raw = u""
        else:
            try:
                protocol_name_raw = unicode(protocol_name_raw)
            except:
                protocol_name_raw = u""

        _rt_prefix = re.compile(u"^RT\\^", re.IGNORECASE)
        _paren_blk = re.compile(u"[\\(（][^\\)）]*[\\)）]")

        protocol_name = _rt_prefix.sub(u"", protocol_name_raw)
        protocol_name = _paren_blk.sub(u"", protocol_name).strip()

        eq  = getattr(ct, "EquipmentInfo", None)
        ref = getattr(eq, "ImagingSystemReference", None) if eq else None
        ims_name = getattr(ref, "ImagingSystemName", u"") if ref else u""

        def _norm_core(s):
            """规范化：去括号内容，统一分隔符，保留字母/数字/下划线，其它都去掉；小写"""
            if not s:
                return u""
            s = re.sub(r"\([^)]*\)", u"", s)          # 去掉 (Adult) 这类括号
            s = s.replace(u"^", u":")                  # 统一分隔符
            s = re.sub(r"[\s:／/\\\-]+", u"_", s)      # 各类分隔符 -> 下划线
            s = re.sub(r"[^0-9a-zA-Z_]+", u"", s)      # 去掉其它符号
            s = re.sub(r"_+", u"_", s).strip("_")      # 压缩多余下划线
            return s.lower()

        def ims_matches_exam(ims_name, station_name, protocol_name):
            ims_n = _norm_core(ims_name)
            st_n  = _norm_core(station_name)
            pr_n  = _norm_core(protocol_name)

            if not st_n:
                return False, u"Station Name is empty;\ncannot compare against the imaging system."
            if st_n not in ims_n:
                return False, u"Imaging system does not contain the Station name:\n'{}' \nvs '{}'.".format(
                    ims_name or u"(none)", station_name or u"(empty)"
                )

            if pr_n:
                if pr_n not in ims_n:
                    return False, u"Imaging system does not contain the protocol name:\n'{}' \nvs '{}' (from Protocol).".format(
                        ims_name or u"(none)", protocol_name_raw
                    )
                return True, u""
            else:
                return False, u"Protocol Name is missing;\nmatched by Station only."

        passed0, msg0 = ims_matches_exam(ims_name, station_name, protocol_name)

        def auto_fn(p=passed0): return p

        def prompt_fn(lbl, val, passed):
            return u"" if (passed0 and not msg0) else msg0
        
        value_text = u"IMS={}\nStation={}\nProtocol={}".format(
            ims_name or u"(none)", station_name or u"(empty)", protocol_name_raw or u"(empty)"
        )

        ct_spr = ("CT-Stopping Power Ratio", value_text, auto_fn, True, prompt_fn)

        info.append(ct_spr)

        # ---- Treatment Position ----
        def _to_text(x):
            try:
                return unicode(x) if x is not None else u""
            except:
                return (str(x) if x is not None else "")

        def _to_3letter(s):
            """把任意写法（全称/带空格/破折号/已是简写）统一成 3-letter code"""
            s = _to_text(s).strip()
            if not s:
                return u""
            up = s.upper().replace(u" ", u"").replace(u"-", u"").replace(u"_", u"")
            # 已是代码或特殊体位
            known = set([u"HFS", u"HFP", u"FFS", u"FFP", u"HFDL", u"HFDR", u"FFDL", u"FFDR",
                        u"SITTING", u"OCULARGAZE"])
            if up in known:
                return up
            # 全称→3-letter 映射
            full2code = {
                u"HEADFIRSTSUPINE": u"HFS",
                u"HEADFIRSTPRONE": u"HFP",
                u"FEETFIRSTSUPINE": u"FFS",
                u"FEETFIRSTPRONE": u"FFP",
                u"HEADFIRSTDECUBITUSLEFT": u"HFDL",
                u"HEADFIRSTDECUBITUSRIGHT": u"HFDR",
                u"FEETFIRSTDECUBITUSLEFT": u"FFDL",
                u"FEETFIRSTDECUBITUSRIGHT": u"FFDR",
                u"SITTING": u"SITTING",
                u"OCULARGAZE": u"OCULARGAZE",
            }
            return full2code.get(up, up)
        ct_position = _to_3letter(getattr(ct, "PatientPosition", u""))

        plan_raw = None
        if hasattr(plan, "PatientPosition") and getattr(plan, "PatientPosition"):
            plan_raw = getattr(plan, "PatientPosition")
        else:
            # Use the selected BeamSet, consistent with CT retrieval above
            plan_raw = getattr(bs_for_ct, "PatientPosition", u"") if bs_for_ct else u""
        
        plan_position = _to_3letter(plan_raw)

        value_text = u"CT='{}' | Plan='{}'".format(ct_position or u"(empty)", plan_position or u"(empty)")

        def prompt_fn(lbl, val, passed, a=ct_position, b=plan_position):
            if passed: return u""
            if not a and not b: return u"Both CT and Plan patient positions are empty."
            if not a: return u"CT patient position is empty."
            if not b: return u"Plan patient position is empty."
            return u"Mismatch: CT='{}' vs Plan='{}'.".format(a, b)

        treat_po = (
            u"Patient position",
            value_text,
            (lambda a=ct_position, b=plan_position: bool(a) and bool(b) and (a == b)),
            False,
            prompt_fn
        )
        info.append(treat_po)

        # ---------- One-line check: Non-derived & non-empty ROIs must have max points ≤ 1000 ----------
        ss = struct_set  # case.PatientModel.StructureSets[ct.Name]
        MAX_POINTS = 1000
        has_ctv_breast_or_chest = False
        has_valid_bolus_head = False

        if self.chk_roi_simplify.Checked:

            def _iter_or_array(obj):
                """把 .NET 集合尽量变成可迭代对象：优先迭代，失败再 ToArray()。"""
                if obj is None:
                    return None
                try:
                    iter(obj)
                    return obj
                except:
                    pass
                if hasattr(obj, "ToArray"):
                    try:
                        return obj.ToArray()
                    except:
                        return None
                return None

            def _get_contours(roi_geom):
                """
                尝试在 roi_geom 或 roi_geom.PrimaryShape 上取出 Contours：
                兼容属性 Contours / OuterContours 或方法 GetContours()。
                """
                holders = [roi_geom, getattr(roi_geom, "PrimaryShape", None)]
                for h in holders:
                    if h is None:
                        continue
                    for name in ("Contours", "OuterContours"):
                        if hasattr(h, name):
                            cts = getattr(h, name)
                            cts = cts() if callable(cts) else cts
                            cts = _iter_or_array(cts)
                            if cts is not None:
                                return cts
                    if hasattr(h, "GetContours"):
                        try:
                            cts = h.GetContours()
                            cts = _iter_or_array(cts)
                            if cts is not None:
                                return cts
                        except:
                            pass
                return None
            
            def _count_points_on_contour(contour, limit=None):
                """优先读现成计数字段；需要时才枚举点，且超过 limit 立即停止。"""
                # 1) 尝试直接用计数字段
                for attr in ("NumberOfPoints", "NumPoints", "PointCount", "Count", "Length"):
                    if hasattr(contour, attr):
                        try:
                            n = int(getattr(contour, attr))
                            return n
                        except:
                            pass

                # 2) 从点集合枚举
                pts = (getattr(contour, "Points", None) or
                    getattr(contour, "PointsOnContour", None))
                if pts is None and hasattr(contour, "GetPoints"):
                    try:
                        pts = contour.GetPoints()
                    except:
                        pts = None
                pts = _iter_or_array(pts)
                if pts is None:
                    return 0

                c = 0
                try:
                    for _ in pts:
                        c += 1
                        # 有阈值时，超过就不再往下数，直接退出
                        if (limit is not None) and (c > limit):
                            break
                except:
                    # 防止奇怪的 .NET 集合抛异常
                    c = 0
                return c

            def _roi_has_contour_exceeding(roi_geom, limit=MAX_POINTS):
                """是否存在任一轮廓点数 > limit（短路）。"""
                contours = _get_contours(roi_geom)
                if contours is None:
                    return False
                for c in contours:
                    n = _count_points_on_contour(c, limit=limit)
                    if n > limit:
                        return True
                return False

            # 收集“非代数 + 非空”但超限的 ROI 名称
            offenders = []

            for roi in case.PatientModel.RegionsOfInterest:
                # 非代数（无表达式）
                if getattr(roi, "DerivedRoiExpression", None) is not None:
                    continue
                # 当前 CT 的几何
                try:
                    geom = ss.RoiGeometries[roi.Name]
                except:
                    continue
                if not geom.HasContours():
                    continue
                # 只要该 ROI 存在任一 >1000 的轮廓就记为 offender

                # 检查 ROI 名称是否是 CTVbreast 或 CTVchest（忽略大小写）
                if roi.Name.lower() in ("ctvbreast", "ctvchest"):
                    has_ctv_breast_or_chest = True

                if roi.Name == "Bolus_Head":
                    if roi.Type == "Support":
                        if roi.RoiMaterial.OfMaterial.Name == "PMMA":
                            has_valid_bolus_head = True
                        
                try:
                    if _roi_has_contour_exceeding(geom, MAX_POINTS):
                        offenders.append(roi.Name)
                except:
                    pass  # 点/线等非常规 ROI 直接忽略

            # —— 单行输出 —— 
            names_display = u"None" if not offenders else u", ".join(offenders)
            passed0 = (not offenders)

            def _auto_validate():
                return passed0

            def _prompt(lbl, val, passed):
                if passed0:
                    return u""
                return u"The following ROIs exceed {} points:\n{}. \nConsider simplifying contours.".format(
                    MAX_POINTS, names_display
                )

            sim_contour = (
                u"ROI over Max Points",
                names_display,
                _auto_validate,  # offenders 为空才通过
                True,
                _prompt
            )
            info.append(sim_contour)

        else:
            for roi in case.PatientModel.RegionsOfInterest:
                try:
                    geom = ss.RoiGeometries[roi.Name]
                except:
                    continue

                if not geom.HasContours():
                    continue

                # === CTV breast / chest ===
                if roi.Name.lower() in ("ctvbreast", "ctvchest"):
                    has_ctv_breast_or_chest = True

                # === Head bolus ===
                if roi.Name == "Bolus_Head":
                    # head_bolus_type = (u"head bolus type", roi.Type, None, True, None)
                    # head_bolus_material = (u"head bolus material", roi.RoiMaterial.OfMaterial.Name, None, True, None)
                    # info.append(head_bolus_type)
                    # info.append(head_bolus_material)
                    if roi.Type == "Support" and roi.RoiMaterial.OfMaterial.Name == "PMMA":
                        has_valid_bolus_head = True

                # 两个都已满足就可以提前退出
                if has_ctv_breast_or_chest and has_valid_bolus_head:
                    break

        return info, has_ctv_breast_or_chest, has_valid_bolus_head

    def get_beam_set_info(self, case, has_ctv_breast_or_chest, has_valid_bolus_head):
        selected_name = str(self.planComboBox.SelectedItem)

        # 1. 找到 plan
        plan = None
        for p in case.TreatmentPlans:
            if p.Name == selected_name:
                plan = p
                break
        if plan is None:
            return []

        info = []
        
        def _iter_or_array(coll):
            if coll is None:
                return
            try:
                for x in coll:
                    yield x
                return
            except:
                pass
            if hasattr(coll, "ToArray"):
                try:
                    for x in coll.ToArray():
                        yield x
                    return
                except:
                    pass
            return
        
        # 2. 定义一个显示用的名字（和 FillBeamSets 保持一致）
        def _bs_display_name(bs):
            name = getattr(bs, "DicomPlanLabel", None)
            if name:
                return name
            return getattr(bs, "Name", "")

        # 3. 从界面读取当前选中的 BeamSet 名称
        selected_bs_name = None
        if getattr(self, "beamSetComboBox", None) is not None and self.beamSetComboBox.SelectedItem:
            selected_bs_name = str(self.beamSetComboBox.SelectedItem)

        # 4. 在 plan.BeamSets 里找到这个 BeamSet 对象
        bs = None
        if selected_bs_name:
            for cand in _iter_or_array(plan.BeamSets):
                if _bs_display_name(cand) == selected_bs_name:
                    bs = cand
                    break

        if bs is None:
            return info

        bs_name = ("BeamSet Name:", bs.DicomPlanLabel, (lambda name=bs.DicomPlanLabel: name.startswith("Ray")),  False,
         lambda lbl, val, passed: "BeamSet name must start with 'Ray'" if not passed else "", {"emph": True})

        bs_type = bs.Modality
        bs_modality = ("Modality:", bs_type, None, True, None, {"color": "MediumSeaGreen"})

        vs = bs.FractionDose.InDoseGrid.VoxelSize
        bs_dg = ("Dose Grid(mm):", '({}, {}, {})'.format(10*vs.x, 10*vs.y, 10*vs.z), None, True, None)

        ps = bs.PatientSetup
        motion = ps.MotionSynchronizationMode
        gating = motion.DisplayName
        bs_motion = ("Gating:", gating if gating else "N/A", None, True, None)

        pdp = bs.Prescription.PrimaryDosePrescription
        Target_ROI = ("Target ROI:", pdp.OnStructure.Name, None, True, None, {"color": "RoyalBlue"})

        dv = pdp.DoseValue / 100  # Gy(RBE)
        nf = bs.FractionationPattern.NumberOfFractions

        def _fmt(x):
            return "{:.2f}".format(x).rstrip("0").rstrip(".")  # 去掉尾随零，例如 1.70→1.7

        Prescribed_Dose = ("Prescribed Dose(Gy(RBE)):", _fmt(dv), None, True, None, {"color": "RoyalBlue"})
        num_fractions = ("Number of Fractions:", nf, None, True, None, {"color": "RoyalBlue"})
        dose_per_fraction = ("Dose per Fraction(Gy(RBE)):", _fmt(dv / nf) if nf > 0 else "0", None, True, None)

        # ===== Setup Beams 检查 =====
        setup_names = []
        passed = False
        prompt_msg = u""

        try:
            if ps.UseSetupBeams:
                setup_names = [sb.Name or u"(unnamed)" for sb in ps.SetupBeams]
            else:
                prompt_msg = u"Setup beams are disabled."
        except:
            prompt_msg = u"Cannot access SetupBeams list."

        expected = [u"PV0_01", u"PV0_02"]

        # 判定逻辑：分步判断
        if len(setup_names) == 2 and sorted(setup_names) == sorted(expected):
            # 数量 = 2 且 名称正确 → 通过
            passed = True
        else:
            passed = False
            if len(setup_names) != 2:
                # 数量不对时：提示“数量问题”
                if not setup_names:
                    prompt_msg = u"No setup beams found."
                else:
                    prompt_msg = u"Expected exactly 2 setup beams, found %d" % (len(setup_names))
            else:
                # 数量对（=2）但名字不对时：提示“名称不匹配”
                prompt_msg = u"Setup beam names must be PV0_01 and PV0_02, got:\n %s" % (u", ".join(setup_names))

        value_txt = u", ".join(setup_names) if setup_names else u"(none)"

        setup_beam_info = (
            "Setup Beams:",
            value_txt,
            (lambda: passed),
            False,
            lambda lbl, val, p: prompt_msg
        )

        # === Robustness Parameters Check ===
        rp = None
        for opt in plan.PlanOptimizations:
            if bs in opt.OptimizedBeamSets:
                rp = opt.OptimizationParameters.RobustnessParameters
                break

        robust = []

        if rp is None:
            robust_none = ("Robustness Parameters",
                "Missing",(lambda: False), False,
                lambda lbl, val, passed: "Robustness must be enabled for all BeamSets.")
            robust.append(robust_none)
        else:
            # ---- Density uncertainty ----
            expected_density = 3.5  # %
            dens_val = getattr(rp.DensityUncertaintyParameters, "DensityUncertainty", None)
            dens_unc = dens_val * 100 if dens_val is not None else None
            def auto_density(val=dens_unc, exp=expected_density):
                return val is not None and abs(val - exp) < 1e-6
            robust_dens_uncer = ("RO Density Uncertainty (%)",
                str(dens_unc) if dens_unc is not None else "N/A",
                auto_density, False,
                lambda lbl, val, passed, exp=expected_density: (
                    "Density uncertainty must be {}%".format(exp) if not passed else "")
            )
            robust.append(robust_dens_uncer)

            # ---- Position uncertainties (cm) ----
            # directions = ["Anterior", "Posterior", "Left", "Right", "Superior", "Inferior"]
            val = getattr(rp.PositionUncertaintyParameters, "PositionUncertaintyPosterior", None)
            robust_pos_uncer = (
                "RO Position Uncertainty (cm)",
                str(val) if val is not None else "N/A",
                None, True, None
            )
            
            robust.append(robust_pos_uncer)

            # === ROI-level Robustness Check (Objective.ConstituentFunctions-based) ===
            try:
                robust_rois = set()

                for opt in plan.PlanOptimizations:
                    try:
                        if bs not in opt.OptimizedBeamSets:
                            continue
                    except:
                        continue

                    obj = getattr(opt, "Objective", None)
                    if not obj:
                        continue

                    funcs = _iter_or_array(getattr(obj, "ConstituentFunctions", None)) or []
                    for f in funcs:
                        try:
                            robust_flag = getattr(f, "UseRobustness", False)
                            if robust_flag:
                                roi_name = None
                                try:
                                    roi = getattr(f, "ForRegionOfInterest", None)
                                    if roi:
                                        roi_name = getattr(roi, "Name", None)
                                except:
                                    pass
                                if roi_name:
                                    robust_rois.add(roi_name)
                        except:
                            pass

                    break

                # 汇总结果
                if not robust_rois:
                    robust.append((
                        "Robust Optimization ROI Check",
                        "None",
                        (lambda: False),
                        False,
                        lambda lbl, val, passed: "At least one ROI must be set for robust optimization."
                    ))
                else:
                    roi_list = ", ".join(sorted(robust_rois))
                    robust.append((
                        "Robust Optimization ROI Check",
                        roi_list,
                        None,   # 人工判断
                        True,   # 手动检查
                        None
                    ))

            except Exception as e:
                robust.append((
                    "Robust Optimization ROI Check",
                    "Error: {}".format(str(e)),
                    (lambda: False), False,
                    lambda lbl, val, passed: "Failed to read robust ROI settings."
                ))


        info.extend([
                bs_name,
                bs_modality,
                bs_dg,
                bs_motion,
                Target_ROI,
                Prescribed_Dose,
                num_fractions,
                dose_per_fraction,
                setup_beam_info
            ])
        
        info.extend(robust)

        # === Gantry: only "All beams use the same angle?" ===
        angles_set = set()
        total_beams = 0
        has_invalid = False

        # === Total BeamSet Time minutes ===

        total_beamset_time_min = 0
        
        beam_sections = []  # 暂存每个 beam 的展示行，汇总先显示

        beam_idx = 0
        for beam in _iter_or_array(getattr(bs, "Beams", None)):
            total_beams += 1
            beam_bg = self.BEAM_ROW_COLORS[beam_idx % len(self.BEAM_ROW_COLORS)]
            beam_idx += 1

            try:
                bname = getattr(beam, "Name", u"") or u"(unnamed)"
            except:
                bname = u"(unnamed)"

            beam_name = (u"Beam Name:", bname, (lambda: True), False, None, {"bg": beam_bg, "emph": True})

            section = [beam_name]

            # === Gantry Angle ===

            ang = getattr(beam, "GantryAngle", None)

            if ang in (45, 90):            # 严格只接受 45 或 90
                angles_set.add(int(ang))   # 归一成 45/90 的整数
            else:
                has_invalid = True         # 包括 None 或其他角度

            # === RS 与 Gantry 匹配检查 ===
            RS_ID_TO_NAME = {'6a0b9391-84c9-44bc-a32e-7dfbc468618f':'Room1RS1_20iT',
                             '4ccf2a4c-11d0-4f33-98e0-29052dab2b23':'Room3RS1_20iT',
                             'cb982fb6-ec59-42d5-998a-7f54678256a8':'Room3RS1_20iT',
                             'cb982fb6-ec59-42d5-998a-7f54678256a7':'Room1RS1_20iT',
                             '5a0a3083-7b70-4ec6-befc-3de23ab3e4e0':'Room3RS1_20iT',
                             '1803f82f-40fe-46e6-aa05-fd530a0fca10':'Room3RS1_20iT'
                            }

            rs_id = getattr(beam, "RangeShifterId", None)

            rs_display = u"None" if not rs_id else RS_ID_TO_NAME.get(rs_id, rs_id)

            rs_text_for_match = (rs_display or u"").strip().lower()

            def _rs_auto(rs_txt=rs_text_for_match, a=ang):
                if rs_txt is None or rs_txt == u"none":
                    # 无 RS：自动通过
                    return True
                if a in (45, 90):
                    expected_prefix = 'room1' if int(a) == 90 else 'room3'
                    return rs_txt.startswith(expected_prefix)
                return False

            def _rs_help(lbl, val, passed, a=ang):
                if passed:
                    return u""
                if a in (45, 90):
                    exp = u"Room1" if int(a) == 90 else u"Room3"
                    return u"Expected RS name (by ID prefix) to start with '{}' for gantry {} deg".format(exp, int(a))
            
            rs_ga = (u"Range Shifter (by gantry match):",
                rs_display, _rs_auto, False, _rs_help, {"bg": beam_bg})
            
            section.append(rs_ga)

            # === Air Gap Min ===
            if rs_id:  # 仅当有 Range Shifter 时再取
                try:
                    if hasattr(beam, "GetMinAirGap"):
                        # 直接读最小 Air Gap
                        min_gap = beam.GetMinAirGap()
                    elif hasattr(beam, "GetAirGap"):
                        # 某些版本只提供 GetAirGap()
                        ag = beam.GetAirGap()
                        min_gap = ag.get("MinAirGap", None)
                except Exception:
                    try:
                        ag = beam.GetAirGap()
                        min_gap = ag.get("MinAirGap", None)
                    except Exception:
                        min_gap = None

                if isinstance(min_gap, (int, float)):
                    value_str = u"{:.2f}".format(float(min_gap))
                else:
                    value_str = u"N/A"
            
                air_gap_min = (u"Air Gap Min (cm):",
                    value_str,
                    None, True, None, {"bg": beam_bg}
                )

                section.append(air_gap_min)

            # === Snout Position ===
            snout_pos = None
            try:
                # RayStation: Ion beam snout position in cm
                snout_pos = getattr(beam, "SnoutPosition", None)
            except Exception:
                snout_pos = None

            if isinstance(snout_pos, (int, float)):
                snout_str = u"{:.2f}".format(float(snout_pos))
            else:
                snout_str = u"N/A"

            def _snout_auto(v=snout_pos):
                # 必须能读到数值且 <= 84 cm
                if not isinstance(v, (int, float)):
                    return False
                return float(v) <= 84.0

            def _snout_help(lbl, val, passed, v=snout_pos):
                if passed:
                    return u""
                if not isinstance(v, (int, float)):
                    return u"SnoutPosition is not available (N/A)."
                return u"Snout position must be <= 84.0 cm \n(current: {:.2f} cm)".format(float(v))

            snout_item = (
                u"Snout Position (cm):",
                snout_str,
                _snout_auto,
                False,          # 不允许人工覆盖：必须小于等于 84 cm
                _snout_help,
                {"bg": beam_bg}
            )
            section.append(snout_item)

            # ===Couch Rotation Angel===
            couch_ro_ang = getattr(beam, "CouchRotationAngle", None)

            def _couch_ro_auto(v=couch_ro_ang):
                # 判断角度是否小于等于7 或者大于等于173且小于360
                if not isinstance(v, (int, float)):
                    return False
                return (v <= 7.0 or (173.0 <= v < 360.0))

            def _couch_ro_help(lbl, val, passed, v=couch_ro_ang):
                if passed:
                    return u""
                if not isinstance(v, (int, float)):
                    return u"CouchRotationAngle is not available (N/A)."
                return u"Couch rotation angle must be <= 7.0 or >= 173 and < 360.0 \n (current: {:.2f} deg)".format(float(v))

            couch_ro_ang_str = u"{:.2f}".format(float(couch_ro_ang)) if isinstance(couch_ro_ang, (int, float)) else u"N/A"

            couch_rotation_item = (
                u"Couch Rotation Angle (deg):",
                couch_ro_ang_str,
                _couch_ro_auto,
                False,          # 不允许人工覆盖：必须满足角度要求
                _couch_ro_help,
                {"bg": beam_bg}
            )

            section.append(couch_rotation_item)

            # === 找到当前 beam 对应的 ScannedBeamProperties ===
            sbp = None
            try:
                for po in plan.PlanOptimizations:
                    tss = getattr(po.OptimizationParameters, "TreatmentSetupSettings", None)
                    if not tss:
                        continue
                    for ts in _iter_or_array(tss):
                        for bset in _iter_or_array(getattr(ts, "BeamSettings", None)) or []:
                            fb = getattr(bset, "ForBeam", None)
                            if fb and getattr(fb, "Name", None) == beam.Name:
                                sbp = getattr(bset, "ScannedBeamProperties", None)
                                break
                        if sbp:
                            break
                    if sbp:
                        break
            except:
                sbp = None

            # === Spot Tune ID ===
            segments = list(_iter_or_array(getattr(beam, "Segments", None)) or [])

            # === Spot Tune ID value ===
            spot_tune_id = None
            spot_tune_source = u"N/A"

            # 1) 优先读取优化结果层级
            if segments:
                try:
                    spots0 = getattr(segments[0], "Spots", None)
                    if spots0:
                        st = getattr(spots0, "SpotTuneId", None)
                        if st:
                            spot_tune_id = st
                            spot_tune_source = u"Segments.Spots.SpotTuneId"
                except:
                    pass

            # 2) 如果未优化 / segments 为空 / 结果层级没有 SpotTuneId，则从设置层级兜底读取
            if not spot_tune_id and sbp:
                try:
                    st = getattr(sbp, "FixedSpotTuneId", None)
                    if st:
                        spot_tune_id = st
                        spot_tune_source = u"FixedSpotTuneId"
                except:
                    pass

            # 3) 仍然读不到
            if not spot_tune_id:
                spot_tune_id = u"N/A"
                spot_tune_source = u"N/A"

            spot_tune_id_text = unicode(spot_tune_id).strip()

            if spot_tune_id_text and spot_tune_id_text.upper() != u"N/A":
                first_char = spot_tune_id_text[0].upper()
                last_five = spot_tune_id_text[-5:] if len(spot_tune_id_text) >= 5 else spot_tune_id_text
            else:
                first_char = None
                last_five = None

            # 校验函数：Spot Tune ID 与粒子类型是否匹配
            def _auto_spot_tune(val=first_char, modality=bs_type):
                if not val:
                    return False
                if val == "P" and modality == "Protons":
                    return True
                if val == "C" and modality == "Carbon":
                    return True
                return False

            def _prompt_spot_tune(lbl, val, passed, modality=bs_type):
                if passed:
                    return u""
                return u"Spot Tune ID '{}' does not match BeamSet Modality '{}'".format(
                    val or u"N/A",
                    modality
                )

            spot_tune_display = u"{}".format(spot_tune_id)
            # 保留 spot_tune_id，同时做自动+手动校验
            spot_tune = (
                u"Spot Tune ID:",
                spot_tune_display,
                lambda v=first_char, m=bs_type: _auto_spot_tune(v, m),
                True,
                lambda lbl, val, passed, v=spot_tune_id, m=bs_type: _prompt_spot_tune(lbl, v, passed, m),
                {"bg": beam_bg}
            )
            section.append(spot_tune)


            # === Spot Pattern ===
            pattern = getattr(sbp, "SpotPattern", "Unknown") if sbp else "Unknown"

            def _auto_pattern(p=pattern):
                return p == "Hexagonal"

            def _prompt_pattern(lbl, val, passed, p=pattern):
                if passed:
                    return ""
                return u"Spot Pattern should be Hexagonal, but is '{}'".format(p)

            spot_pattern_check = (
                u"Spot Pattern", pattern,
                _auto_pattern, False, _prompt_pattern, {"bg": beam_bg}
            )
            section.append(spot_pattern_check)

            # === Energy Layer Spacing ===
            if sbp:
                energy_mode       = getattr(sbp, "EnergySelectionMode", "Unknown")
                energy_separation = getattr(sbp, "EnergyLayerSeparation", None)
                energy_factor     = getattr(sbp, "EnergyLayerSeparationFactor", None)
            else:
                energy_mode, energy_separation, energy_factor = "Unknown", None, None

            expected_mode_energy = None
            expected_val_energy  = None
            passed_energy        = False
            warn_msg_energy      = ""

            if first_char == "P":
                expected_mode_energy = "Auto"
                expected_val_energy = 1.3
                if energy_mode == "Automatic" and isinstance(energy_factor, (int, float)) and abs(energy_factor - 1.3) < 1e-3:
                    passed_energy = True
            elif first_char == "C":
                expected_mode_energy = "Constant"
                if last_five == "RiFi4":
                    expected_val_energy = 0.6
                    if energy_mode == "ConstantLayerSeparation" and isinstance(energy_separation, (int, float)) and abs(energy_separation - 0.6) < 1e-3:
                        passed_energy = True
                elif last_five == "RiFi3":
                    expected_val_energy = 0.3
                    if energy_mode == "ConstantLayerSeparation" and isinstance(energy_separation, (int, float)) and abs(energy_separation - 0.3) < 1e-3:
                        passed_energy = True
                else:
                    warn_msg_energy = u"Unexpected SpotTuneId ending '{}' for Carbon beam.".format(last_five)

            def _auto_energy(passed=passed_energy):
                return passed

            def _prompt_energy(
                lbl, val, passed,
                warn_msg=warn_msg_energy,
                mode=energy_mode,
                factor=energy_factor,
                separation=energy_separation,
                expected_mode=expected_mode_energy,
                expected_val=expected_val_energy
            ):
                if passed:
                    return ""
                if warn_msg:
                    return warn_msg
                if mode == "Automatic":
                    got_val = factor
                elif mode == "ConstantLayerSeparation":
                    got_val = separation
                else:
                    got_val = "?"
                return u"Energy Layer Spacing mismatch: got {} {}, expected {} {}".format(
                    mode, got_val, expected_mode, expected_val
                )

            # 显示（独立变量）
            if energy_mode == "Automatic":
                display_val_energy = u"Auto {}".format(energy_factor if energy_factor is not None else "?")
            elif energy_mode == "ConstantLayerSeparation":
                display_val_energy = u"Constant {}".format(energy_separation if energy_separation is not None else "?")
            else:
                display_val_energy = u"{}".format(energy_mode)

            energy_spacing = (
                u"Energy Layer Spacing",
                display_val_energy,
                _auto_energy, True, _prompt_energy, {"bg": beam_bg}
            )
            section.append(energy_spacing)


            # === Spot Spacing ===
            #   SelectSpotSpacingAutomatically (bool) + SpotSpacingSeparationFactor/SpotLineSpacing
            if sbp:
                auto_flag_raw  = getattr(sbp, "SelectSpotSpacingAutomatically", None)    # bool
                ss_factor      = getattr(sbp, "SpotSpacingSeparationFactor", None)       # float (Auto)
                ss_constant    = getattr(sbp, "SpotLineSpacing", None)                   # float (Constant)
            else:
                auto_flag_raw, ss_factor, ss_constant = None, None, None

            # 更稳健的判定：不要用 "is True/False"
            if auto_flag_raw is None:
                spacing_mode_ss, spacing_val_ss = "Unknown", None
            else:
                if bool(auto_flag_raw):
                    spacing_mode_ss, spacing_val_ss = "Auto", ss_factor
                else:
                    spacing_mode_ss, spacing_val_ss = "Constant", ss_constant

            # 显示（独立变量）
            display_val_spacing = u"{} {}".format(
                spacing_mode_ss or u"?",
                u"{:.1f}".format(spacing_val_ss) if isinstance(spacing_val_ss, (int, float)) else u"?"
            )

            # 期望（Spot Spacing 绝不会是 1.0；1.0 是 Lateral Margin 的规则）
            expected_mode_ss, expected_val_ss = None, None
            passed_spacing = False
            warn_msg_spacing = ""
            expected_relation_ss = u"=="

            _has_gating = (isinstance(gating, basestring) and gating.strip().upper().startswith("ANZAI"))
            if _has_gating:
                if has_valid_bolus_head:
                    if first_char == "P":
                        expected_mode_ss, expected_val_ss = "Auto", 0.5
                    elif first_char == "C":
                        expected_mode_ss, expected_val_ss = "Auto", 0.4
                else:
                    expected_mode_ss, expected_val_ss = "Auto", 0.4
            elif first_char == "C":
                expected_mode_ss, expected_val_ss = "Auto", 0.7
                expected_relation_ss = u"<="
            elif first_char == "P":
                expected_mode_ss, expected_val_ss = "Auto", 0.5
                expected_relation_ss = u"<="


            if expected_mode_ss and (expected_val_ss is not None):
                if (spacing_mode_ss == expected_mode_ss and
                    isinstance(spacing_val_ss, (int, float))):

                    if expected_relation_ss == u"<=":
                        if float(spacing_val_ss) <= float(expected_val_ss) + 1e-3:
                            passed_spacing = True
                    else:
                        if abs(float(spacing_val_ss) - float(expected_val_ss)) < 1e-3:
                            passed_spacing = True
            else:
                warn_msg_spacing = u"Unexpected Spot Spacing condition: mode={}, val={}".format(
                    spacing_mode_ss, spacing_val_ss
                )

            def _auto_spacing(passed=passed_spacing):
                return passed

            def _prompt_spacing(
                lbl, val, passed,
                warn_msg=warn_msg_spacing,
                spacing_mode=spacing_mode_ss,
                spacing_val=spacing_val_ss,
                expected_mode=expected_mode_ss,
                expected_val=expected_val_ss,
                expected_relation=expected_relation_ss
            ):
                if passed:
                    return ""
                if warn_msg:
                    return warn_msg
                return u"Spot Spacing mismatch: got {} {}, expected {} {} {}".format(
                    spacing_mode or "?",
                    u"{:.1f}".format(spacing_val) if isinstance(spacing_val, (int, float)) else "?",
                    expected_mode or "?",
                    expected_relation or "==",
                    u"{:.1f}".format(expected_val) if isinstance(expected_val, (int, float)) else "?"
                )

            spot_spacing_check = (
                u"Spot Spacing",
                display_val_spacing,
                _auto_spacing,
                True,   # 符合自动通过，不符合进入人工裁决
                _prompt_spacing, {"bg": beam_bg}
            )
            section.append(spot_spacing_check)


            # === Target margins Lateral ===
            if sbp:
                lat_mode_raw = getattr(sbp, "SpotSelectionLateralMarginMode", None)              # "Constant"/"Automatic"
                lat_const    = getattr(sbp, "SpotSelectionLateralMargin", None)                  # float (Constant)
                lat_scale    = getattr(sbp, "SpotSelectionLateralMarginScaleFactor", None)       # float (Automatic)
            else:
                lat_mode_raw, lat_const, lat_scale = "Unknown", None, None

            if lat_mode_raw == "Constant":
                lat_mode_disp = "Constant"
                lat_val_disp  = lat_const
            elif lat_mode_raw == "Automatic":
                lat_mode_disp = "Auto"
                lat_val_disp  = lat_scale
            else:
                lat_mode_disp, lat_val_disp = (lat_mode_raw or "Unknown"), None

            display_val_lat = u"{} {}".format(
                lat_mode_disp,
                u"{:.1f}".format(lat_val_disp) if isinstance(lat_val_disp, (int, float)) else u"?"
            )

            expected_mode_lat, expected_val_lat = None, None
            expected_text_lat = u"Unknown"
            passed_lateral = False

            if first_char == "P":  # Proton
                # 原规则是 Constant 0.5；现在放宽为 Constant <= 0.5
                expected_mode_lat, expected_val_lat = "Constant", 0.5
                expected_text_lat = u"Constant <= 0.5"

                if (lat_mode_disp == "Constant" and
                    isinstance(lat_const, (int, float)) and
                    float(lat_const) <= 0.5 + 1e-3):
                    passed_lateral = True

            elif first_char == "C":  # Carbon
                # Carbon 允许两种情况：
                # 1) Auto 1.0
                # 2) Constant 0.0
                expected_mode_lat, expected_val_lat = "Auto/Constant", None
                expected_text_lat = u"Auto 1.0 or Constant 0.0"

                if (lat_mode_disp == "Auto" and
                    isinstance(lat_scale, (int, float)) and
                    abs(float(lat_scale) - 1.0) < 1e-3):
                    passed_lateral = True

                elif (lat_mode_disp == "Constant" and
                    isinstance(lat_const, (int, float)) and
                    abs(float(lat_const) - 0.0) < 1e-3):
                    passed_lateral = True

            def _auto_lat(passed=passed_lateral):
                return passed

            def _prompt_lat(
                lbl, val, passed,
                display_val=display_val_lat,
                expected_text=expected_text_lat
            ):
                if passed:
                    return ""
                return u"Lateral Target Margin mismatch: got {}, expected {}".format(
                    display_val, expected_text
                )

            lat_margin_check = (
                u"Target margins Lateral",
                display_val_lat,
                _auto_lat,
                True,   # 符合自动通过，不符合进入人工裁决
                _prompt_lat, {"bg": beam_bg}
            )
            section.append(lat_margin_check)


            # === Spot meterset ===
            # === Spot minimum particle count check (unit: ×10^6 NP/fx) ===
            min_spot_val_ui = None
            try:
                if getattr(beam, "PrimaryDosimeterUnit", None) == "NumberOfParticles":
                    try:
                        beam_np_per_fx = float(beam.GetBeamNP())
                    except:
                        beam_np_per_fx = None

                    if beam_np_per_fx:
                        layer_mins = []
                        for seg in segments:
                            spots = getattr(seg, "Spots", None)
                            if not spots:
                                continue
                            weights = getattr(spots, "Weights", None)
                            delivery = getattr(spots, "SpotsDelivery", None)
                            if weights is None or delivery is None:
                                continue

                            for layer in getattr(delivery, "LayersForDelivery", []):
                                idxs  = list(getattr(layer, "SpotIndices", []) or [])
                                fracs = list(getattr(layer, "WeightFractions", []) or [])
                                if not idxs or not fracs:
                                    continue

                                # 实际交付到该层的 spot 值 (单位: ×10^6 NP/fx)
                                vals_ui = [(weights[i] * frac * beam_np_per_fx) / 1.0e6
                                        for (i, frac) in zip(idxs, fracs)]
                                if vals_ui:
                                    layer_mins.append(min(vals_ui))

                        if layer_mins:
                            min_spot_val_ui = min(layer_mins)
                else:
                    min_spot_val_ui = "Not NP mode"
            except:
                min_spot_val_ui = "Error"

            def _auto_min_spot(val=min_spot_val_ui, fc=first_char, has_breast=has_ctv_breast_or_chest):
                if not isinstance(val, (int, float)):
                    return False
                if fc == 'P':
                    return val > (1.2 if has_breast else 0.6)
                elif fc == 'C':
                    return val > 0.015
                return False

            def _prompt_min_spot(lbl, val, passed, fc=first_char):
                if passed:
                    return ""
                if not isinstance(val, (int, float)):
                    return u"Cannot determine spot particle count"
                if fc == 'P':
                    return u"Min spot {:.4f} < required {} (10^6 NP/fx)".format(
                        val, 1.2 if has_ctv_breast_or_chest else 0.6)
                elif fc == 'C':
                    return u"Min spot {:.4f} < required 0.015 (10^6 NP/fx)".format(val)
                return u"Unsupported modality"

            spot_min_layer_check = (
                u"Min spot (10^6 NP/fx):",
                min_spot_val_ui if isinstance(min_spot_val_ui, (int, float)) else unicode(min_spot_val_ui),
                _auto_min_spot,
                False,
                _prompt_min_spot, {"bg": beam_bg}
            )
            section.append(spot_min_layer_check)

            # === Beam Time ===
            PROTON_DIVISOR = 10000000000.0
            ION_DIVISOR = 300000000.0

            projectile = None
            divisor = None
            time_per_point = None
            time_per_pulse = None

            if first_char == 'C':
                projectile = "ION"
                divisor = ION_DIVISOR
                time_per_point = 0.00258
                time_per_pulse = 5.06
            elif first_char == "P":
                projectile = "PROTON"
                divisor = PROTON_DIVISOR
                time_per_point = 0.00525
                time_per_pulse = 3.63

            beam_time_value = u"N/A"
            beam_time_ok = False
            beam_time_prompt = u""

            beam_time_value = u"N/A"

            if divisor is not None and segments:
                try:
                    total_points = 0
                    total_pulses = 0

                    beam_mu = beam.BeamMU if hasattr(beam, 'BeamMU') else 0.0
                    total_particles = beam_mu * 1e9

                    # 复用前面已经读出的 segments
                    for seg in segments:
                        layer_spots = 0

                        if hasattr(seg, 'Spots') and hasattr(seg.Spots, 'Weights'):
                            weights = seg.Spots.Weights
                            if weights is not None:
                                for w in weights:
                                    layer_spots += 1

                        if layer_spots == 0:
                            continue

                        total_points += layer_spots

                        relative_weight = seg.RelativeWeight if hasattr(seg, 'RelativeWeight') else 0.0
                        layer_particles = relative_weight * total_particles

                        n = layer_particles / divisor
                        if n > 0:
                            pulses_per_layer = int(math.ceil(n))
                        else:
                            pulses_per_layer = 0

                        total_pulses += pulses_per_layer

                    if total_points > 0:
                        total_seconds = (total_points * time_per_point) + (total_pulses * time_per_pulse)
                        time_min = round(total_seconds / 60.0, 2)

                        beam_time_value = u"{:.2f}".format(float(time_min))
                        total_beamset_time_min += time_min

                except:
                    beam_time_value = u"N/A"

            beam_time = (
                u"Beam Time(min)",
                beam_time_value,
                (lambda: True),   # 仅展示，不作为检查项失败
                False,
                None,
                {"bg": beam_bg}
            )

            section.append(beam_time)

            # Item Collection
            beam_sections.append(section)

        # 判定：必须所有 beam 都是有效角度，且唯一角
        is_same = (total_beams > 0) and (not has_invalid) and (len(angles_set) == 1)
        common_angle = list(angles_set)[0] if is_same else None

        gantry_angle = (
            u"Gantry angle(deg)",
            (u"%d" % common_angle) if common_angle is not None else u"No",
            (lambda ok=is_same: ok), False,
            lambda lbl, val, passed: "Gantry angles must be consistent" if not passed else ""
        )

        info.append(gantry_angle)

        total_beamset_time = (
            u"Total BeamSet Time(min):", 
            u"{:.2f}".format(float(total_beamset_time_min)),
            (lambda: True), False, None
        )
        info.append(total_beamset_time)

        for section in beam_sections:
            info.extend(section)

        return info


    def updatePrintButtonState(self):
        """
        遍历所有的 (passCb, failCb) 对，
        只要有任意一对既没勾 Pass 也没勾 Fail，就禁用 Print。
        否则启用 Print。
        """
        for passCb, failCb in self._manualCheckPairs:
            if not (passCb.Checked or failCb.Checked):
                self.printButton.Enabled = False
                return
        self.printButton.Enabled = True

    # === Section Master-Pass Helpers (ADD) ======================================

    # 映射：每个 section 在 TableLayoutPanel 中的行范围（仅条目行，不含标题/总开关）
    # 例如 { "Basic Information": (start_row, end_row) }
    # 在 DisplayAllModules() 每次重绘时都会重置
    # self._moduleRanges = {}

    # 映射：每个 section 的“总开关”CheckBox 控件引用
    # 例如 { "Basic Information": chkAllPass }
    # self._sectionMasterPass = {}

    # 防抖：防止 master 与 children 同步时互相递归触发
    # self._suppressMasterSync = False

    def _apply_pass_to_section(self, section, checked):
        rng = self._moduleRanges.get(section)
        if not rng:
            return
        start_row, end_row = rng
        p = self.patientInfoPanel

        for ctrl in p.Controls:
            try:
                if isinstance(ctrl, CheckBox) and getattr(ctrl, "Tag", None) == "pass":
                    r = p.GetRow(ctrl)
                    if start_row <= r <= end_row:
                        # 同步 PASS
                        if ctrl.Checked != checked:
                            ctrl.Checked = checked
                        # 同步 FAIL（确保互斥一致）
                        try:
                            fail_cb = p.GetControlFromPosition(4, r)  # 第5列=索引4
                            if isinstance(fail_cb, CheckBox) and getattr(fail_cb, "Tag", None) == "fail":
                                if fail_cb.Checked and checked:
                                    fail_cb.Checked = False
                        except:
                            pass
            except:
                pass

        # 统一更改后刷新 Print 按钮可用状态
        if hasattr(self, "updatePrintButtonState"):
            self.updatePrintButtonState()

    def _sync_master_from_children(self, section):
        """统计子项 PASS 勾选数，反向同步总开关（全选/非全选）。"""
        if self._suppressMasterSync:
            return
        rng = self._moduleRanges.get(section)
        master = self._sectionMasterPass.get(section)
        if not rng or master is None:
            return

        start_row, end_row = rng
        p = self.patientInfoPanel
        total = 0
        checked = 0

        for ctrl in p.Controls:
            try:
                if isinstance(ctrl, CheckBox) and getattr(ctrl, "Tag", None) == "pass":
                    r = p.GetRow(ctrl)
                    if start_row <= r <= end_row:
                        total += 1
                        checked += 1 if ctrl.Checked else 0
            except:
                pass

        new_state = (total > 0 and checked == total)
        if master.Checked != new_state:
            self._suppressMasterSync = True
            try:
                master.Checked = new_state
            finally:
                self._suppressMasterSync = False

    def _on_child_pass_changed(self, sender, e):
        """子项 PASS 变动时，基于行号反查所属 section 并同步 master。"""
        try:
            r = self.patientInfoPanel.GetRow(sender)
        except:
            return
        section = self._find_section_for_row(r)
        if section:
            self._sync_master_from_children(section)


    def _find_section_for_row(self, row_idx):
        """根据行号反查该行属于哪个 section；找不到返回 None。"""
        for name, (start, end) in self._moduleRanges.items():
            if start <= row_idx <= end:
                return name
        return None

    # ============================================================================


    def addRow(self,
            row,
            labelText,
            valueText,
            auto_validate=None,
            manual_check=True,
            prompt=None,
            ui=None):
        p = self.patientInfoPanel
        """
        兼容 UI 扩展：
        - ui.get("bg"):   Color，用于 Beam 相关行的整行底色（包含空白）。
        - ui.get("emph"): bool，对 Item 与 Value 同时加粗并字号+1（BeamSet/Beam 名称行）。
        - ui.get("color"): 颜色，可以是 Color 对象或颜色名字符串，用于 Item/Value 字体颜色。
        """
        bg   = ui.get("bg")   if isinstance(ui, dict) else None
        emph = bool(ui.get("emph")) if isinstance(ui, dict) else False
        color = None

        if isinstance(ui, dict):
            c = ui.get("color", None)
            if c:
                # 既支持直接传 Color 对象，也支持传字符串，比如 "Blue"、"RoyalBlue"
                try:
                    if hasattr(c, "A"):   # 粗暴判断一下是不是 Color 对象
                        color = c
                    else:
                        color = getattr(Color, c, Color.Blue)
                except:
                    pass

        # === 1) 行背景遮罩（整行底色，不影响对齐/交互） ===
        if bg is not None:
            self._rowBgMap[row] = bg

        # —— 第1列：标签 —— 
        lbl = Label()
        lbl.Text      = labelText
        lbl.Font      = Font("Arial", 10, FontStyle.Bold)
        lbl.AutoSize  = True
        lbl.TextAlign = ContentAlignment.MiddleRight
        lbl.Anchor    = AnchorStyles.Right
        lbl.Tag = "item"

        if emph:
            try:
                base = lbl.Font
                lbl.Font = Font(base.FontFamily, base.Size + 1, FontStyle.Bold)
            except:
                lbl.Font = Font("Arial", 11, FontStyle.Bold)

        if color is not None:
            lbl.ForeColor = color

        p.Controls.Add(lbl, 0, row)


        # —— 第2列：值 —— 
        val = Label()
        txt = valueText
        if not isinstance(txt, basestring):
            try:
                txt = unicode(txt)
            except:
                txt = u"(unprintable)"   # 或者调用你的 _fmt_xxx

        val.Text = txt
        val.Font      = Font("Arial", 10, FontStyle.Regular)
        val.AutoSize  = True
        val.TextAlign = ContentAlignment.MiddleLeft
        val.Anchor    = AnchorStyles.Left
        val.Tag = "value"

        val.MaximumSize = Size(getattr(self, "_contentColMaxWidth", 420), 0)

        if emph:
            try:
                base_v = val.Font
                val.Font = Font(base_v.FontFamily, base_v.Size + 1, FontStyle.Bold)
            except:
                val.Font = Font("Arial", 11, FontStyle.Bold)

        if color is not None:
            val.ForeColor = color

        p.Controls.Add(val, 1, row)

        # —— 第3列：图标 & 第4列：手动勾选框 —— 
        icon = Label()
        icon.AutoSize = True
        icon.Anchor   = AnchorStyles.None
        icon.Tag = "status"

        # 第4/5列：人工判断复选框
        passCb = CheckBox()
        failCb = CheckBox()
        passCb.AutoSize = True
        passCb.Anchor = AnchorStyles.None
        failCb.AutoSize = True
        failCb.Anchor = AnchorStyles.None
        passCb.Tag = "pass"
        failCb.Tag = "fail"
        # 让该 PASS 复选框知道归属哪个 section（用于反向同步 master）
        # setattr(passCb, "_section", getattr(self, "_current_section_title", None))

        # 绑定反向同步：当某个 PASS 改变时（手动或代码），同步 master 的勾选外观
        passCb.CheckedChanged += self._on_child_pass_changed


        # —— 第6列：提示（占位）——
        err = Label()
        err.Margin    = Padding(0)
        err.AutoSize = True
        err.Anchor   = AnchorStyles.Left
        err.Text     = ""  # 先占位，无论 prompt 与否
        err.Font      = Font("Arial", 9, FontStyle.Italic)
        err.Tag = "prompt"

        # 1) 始终将这一对复选框保存，以便统一检查
        self._manualCheckPairs.append((passCb, failCb))

        # 2) 互斥 + 刷新 Print 按钮状态
        def onPassChanged(s, e):
            failCb.Enabled = not passCb.Checked
            if passCb.Checked and failCb.Checked:
                failCb.Checked = False
            self.updatePrintButtonState()
        def onFailChanged(s, e):
            passCb.Enabled = not failCb.Checked
            if failCb.Checked and passCb.Checked:
                passCb.Checked = False
            self.updatePrintButtonState()

        passCb.CheckedChanged += onPassChanged
        failCb.CheckedChanged += onFailChanged

        # Case A: 纯手动模式（auto_validate=None, manual_check=True）
        if auto_validate is None and manual_check:
            # ➤ 只做手动校验，图标用 ⚠，下面会添加勾选框
            icon.Text      = u"\u26A0"  # ⚠
            icon.Font      = Font("Segoe UI Symbol", 12, FontStyle.Bold)
            icon.ForeColor = Color.Gold

            p.Controls.Add(icon, 2, row)
            p.Controls.Add(passCb, 3, row)
            p.Controls.Add(failCb, 4, row)

            # 提示文字（可选）
            if prompt:
                err.Text = prompt if isinstance(prompt, str) \
                            else prompt(labelText, valueText, None)

        # Case B: 纯自动否决模式（auto_validate!=None, manual_check=False）
        elif auto_validate is not None and not manual_check:
            passed = auto_validate()

            icon.Text      = u"\u2714" if passed else u"\u274C"  # ✔ / ✖
            icon.Font      = Font("Segoe UI Symbol", 12, FontStyle.Bold)
            icon.ForeColor = Color.Green if passed else Color.Red

            passCb.Checked = passed
            failCb.Checked = not passed

            passCb.Enabled = False
            failCb.Enabled = False

            p.Controls.Add(icon, 2, row)
            p.Controls.Add(passCb, 3, row)
            p.Controls.Add(failCb, 4, row)
           
            # 仅在失败时显示提示
            if prompt and not passed:
                err.Text = prompt if isinstance(prompt, str) \
                       else prompt(labelText, valueText, passed)

        # Case C: 自动+手动模式（auto_validate!=None, manual_check=True）
        else:
            # 执行自动校验
            passed = auto_validate()

            if passed:
                # 自动通过：显示 ✔，不需要手动勾选
                icon.Text      = u"\u2714"
                icon.Font      = Font("Segoe UI Symbol", 12, FontStyle.Bold)
                icon.ForeColor = Color.Green
                passCb.Checked = True
                failCb.Checked = False
                passCb.Enabled = False
                failCb.Enabled = False
            else:
                # 自动失败：显示 ⚠ 并弹出手动勾选框
                icon.Text      = u"\u26A0"
                icon.Font      = Font("Segoe UI Symbol", 12, FontStyle.Bold)
                icon.ForeColor = Color.Gold
                
            p.Controls.Add(icon, 2, row)
            p.Controls.Add(passCb, 3, row)
            p.Controls.Add(failCb, 4, row)

            # 提示文字（可选）
            if prompt:
                err.Text = prompt if isinstance(prompt, str) \
                        else prompt(labelText, valueText, passed)

        p.Controls.Add(err, 5, row) 

        # 设置背景色（如果有）
        if bg is not None:
            # 这一行涉及到的控件都刷一遍；某些分支里 icon/pass/fail 可能未加入，但设色不影响
            for ctrl in (lbl, val, icon, passCb, failCb, err):
                try:
                    if ctrl is not None:
                        ctrl.BackColor = bg
                except:
                    pass
        
        self.updatePrintButtonState()
        p.Invalidate()              


    def DisplayAllModules(self, patient, case):
        self.patientInfoPanel.Controls.Clear()
        del self._manualCheckPairs[:]
        self._rowBgMap.clear()

        # —— 新增：重置 section 映射 —— #
        self._moduleRanges = {}
        self._sectionMasterPass = {}
        self._suppressMasterSync = False

        plan_info, has_ctv_breast_or_chest, has_valid_bolus_head = self.get_plan_info(case)

        # 模块列表，顺序就是显示顺序
        modules = [
        ("Basic Information", self.get_basic_info(patient)),
        ("Plan Information",  plan_info),
        ("BeamSet Information",  self.get_beam_set_info(case, has_ctv_breast_or_chest, has_valid_bolus_head))
        ]

        # 冻结导出上下文：一次性把 PatientID / PlanName 记住
        self._freeze_export_context(patient, plan_info_rows=modules[1][1])

        # 计算总行数并生成 RowStyles
        module_count = len(modules)
        total_rows = sum(1 + len(items) for _, items in modules) \
                    + 2*(module_count - 1) + 1
        self.patientInfoPanel.RowCount = total_rows

        self.patientInfoPanel.RowStyles.Clear()
        for _ in range(total_rows):
            self.patientInfoPanel.RowStyles.Add(RowStyle(SizeType.AutoSize))

        headers = ["Item", "Content", "Status", "Pass", "Fail", "Prompt"]
        for col, text in enumerate(headers):
            hdr = Label()
            hdr.Text      = text
            hdr.Font      = Font("Arial", 10, FontStyle.Bold)
            hdr.AutoSize  = True
            hdr.TextAlign = ContentAlignment.MiddleCenter
            hdr.Anchor    = AnchorStyles.None
            self.patientInfoPanel.Controls.Add(hdr, col, 0)

        spacer = Label()
        spacer.AutoSize = False
        spacer.Height   = 8             # 想要多高就写多少
        # 横跨所有 6 列
        self.patientInfoPanel.Controls.Add(spacer, 0, 1)
        self.patientInfoPanel.SetColumnSpan(spacer, 6)

        # 渲染
        row = 2
        for mi, (title, items) in enumerate(modules):
            # 模块标题
            hdr = Label()
            hdr.Text      = title
            hdr.Font      = Font("Arial", 12, FontStyle.Bold)
            hdr.AutoSize  = False
            hdr.Height    = 25
            hdr.Width = 400
            hdr.Anchor    = AnchorStyles.Left
            self.patientInfoPanel.Controls.Add(hdr, 0, row)
            self.patientInfoPanel.SetColumnSpan(hdr, 6)
            row += 1

            #  —— 只对 Basic Information 插入“总开关”CheckBox —— #
            if title == "Basic Information":
                chkAllPass = CheckBox()
                chkAllPass.Text = "Pass all in this section"
                chkAllPass.AutoSize = True
                chkAllPass.Anchor = AnchorStyles.Right
                # 标题下一行右侧（第 6 列，索引 5）
                self.patientInfoPanel.Controls.Add(chkAllPass, 5, row)

                def _on_master_checked(sender, e):
                    # Master → Children 批量设置时，短暂屏蔽反向回写 master
                    self._suppressMasterSync = True
                    try:
                        self._apply_pass_to_section("Basic Information", chkAllPass.Checked)
                    finally:
                        self._suppressMasterSync = False
                    # 再同步一次，确保 master 外观与子项一致
                    self._sync_master_from_children("Basic Information")

                chkAllPass.CheckedChanged += _on_master_checked
                self._sectionMasterPass["Basic Information"] = chkAllPass
                row += 1  # 总开关独占一行

            # 3) 标记当前 section，供 addRow 给 PASS 子项打上归属
            self._current_section_title = title

            # 4) 记录本 section 条目开始行
            _section_start_row = row

            # 模块内容
            for item in items:
                # 兼容 5 元组（无 ui）与 6 元组（附 ui）
                if len(item) == 6:
                    lbl, val, auto_fn, manual, prompt, ui = item
                else:
                    lbl, val, auto_fn, manual, prompt = item
                    ui = None

                # 传给 addRow；addRow 需要支持可选参数 ui=None
                self.addRow(
                    row, lbl, val,
                    auto_validate=auto_fn,
                    manual_check=manual,
                    prompt=prompt,
                    ui=ui  # <- 新增：把 ui 往下传
                )
                row += 1

            # 6) 记录本 section 条目结束行
            self._moduleRanges[title] = (_section_start_row, row - 1)

            # 7) 初次渲染后，同步一次 master 外观（全选/非全选）
            if title == "Basic Information":
                self._sync_master_from_children("Basic Information")

            # 3.3 如果不是最后一个模块，就插入一个空行做分隔
            if mi < module_count - 1:
                for _ in range(2):
                    spacer = Label()
                    spacer.AutoSize = False
                    spacer.Height   = 10   # 每行 10 像素
                    self.patientInfoPanel.Controls.Add(spacer, 0, row)
                    self.patientInfoPanel.SetColumnSpan(spacer, 6)
                    row += 1

        self.patientInfoPanel.PerformLayout()

        self.updatePrintButtonState()

    # ============ helpers inside PlanCheckWindow ============
    def _status_from_icon_text(self, txt):
        """
        符号 → 结果：
        ✔ (U+2714 / ✓ U+2713) -> PASS
        ✖ (U+274C)            -> FAIL
        ⚠ (U+26A0)            -> WARN
        """
        s = (unicode(txt or u"")).strip()
        if u"\u2714" in s or u"\u2713" in s or u"✔" in s or u"✓" in s:
            return u"PASS"
        if u"\u274C" in s or u"✖" in s:
            return u"FAIL"
        if u"\u26A0" in s or u"⚠" in s:
            return u"WARN"
        return u""
    
    def _collect_auto_records(self):
        """
        仅采集自动检查的结果（基于第2列图标 ✔/✖/⚠）。
        行结构保持与最终导出一致： (Item, Value, AutoResult, FinalResult, Prompt)
        这里让 FinalResult = AutoResult（自动日志只体现自动判断）。
        """
        p = self.patientInfoPanel

        # 归并每一行的控件
        rows_map = {}
        for ctrl in p.Controls:
            try:
                pos = p.GetPositionFromControl(ctrl)
            except:
                continue
            r, c = pos.Row, pos.Column
            rows_map.setdefault(r, {})[c] = ctrl

        def _txt(ctrl):
            try:
                return unicode(getattr(ctrl, "Text", u"") or u"")
            except:
                return u""

        out = []
        for r in sorted(rows_map.keys()):
            cols = rows_map[r]
            # 以是否存在 CheckBox（第3/4列）来判定是否为数据行（与你现有导出逻辑保持一致）
            pass_cb = cols.get(3, None)
            fail_cb = cols.get(4, None)
            has_checkbox = (
                (pass_cb is not None and pass_cb.GetType().Name == "CheckBox") or
                (fail_cb is not None and fail_cb.GetType().Name == "CheckBox")
            )
            if not has_checkbox:
                continue

            item   = _txt(cols.get(0))
            value  = _txt(cols.get(1))
            icon   = cols.get(2)
            prompt = _txt(cols.get(5)).strip()

            auto_res  = self._status_from_icon_text(_txt(icon))
            final_res = auto_res  # 自动日志中：FinalResult = AutoResult

            out.append((item, value, auto_res, final_res, prompt))
        return out


    def _auto_export_after_check(self, rows_auto):
        """
        在“Check”完成后静默导出一份自动日志。
        目录：<默认目录>/auto/
        文件：<PatientID>_<yyyy-mm-dd_HH-MM-SS>_auto.csv
        OperatorID 传空（或传 'AUTO' 以示区分）。
        """
        if not rows_auto:
            return

        base_dir = self._default_base_dir()
        save_dir = IO.Path.Combine(base_dir, u"auto")
        self._ensure_dir(save_dir)

        # PatientID 取值统一走你的现有方式
        patient_id_cached = getattr(self, "_export_patient_id", None)
        if patient_id_cached:
            patient_id = patient_id_cached
        else:
            pid_raw = getattr(getattr(self, "currentPatient", None), "PatientID", None) or u"UnknownID"
            patient_id = self._sanitize_filename(pid_raw)


        timestamp = DateTime.Now.ToString("yyyy-MM-dd_HH-mm-ss")
        fname = u"{}_{}_auto.csv".format(patient_id, timestamp)
        path  = IO.Path.Combine(save_dir, fname)

        # 推荐保持空字符串，若要区分可写 u"AUTO"
        self._write_csv_with_header(path, u"", rows_auto, delimiter=u",", encoding="utf-8-sig")

        # （可选）轻量提示，不打断流程
        # self.statusLabel.Text = u"Auto report saved: {}".format(path)


    def _collect_final_records(self):
        """
        只导出含有 Pass/Fail 复选框的“数据行”，并读取 Status 图标作为 AutoResult：
        返回行: (Item, Value, AutoResult, FinalResult)
        - Item        : 第0列 Label.Text
        - Value       : 第1列 Label.Text
        - AutoResult  : 直接由第2列 Label 的图标字符判定 (✔/✖/⚠)
        - FinalResult : 只看第3/4列 CheckBox 勾选（你的UI已保证互斥且必勾）
        """
        p = self.patientInfoPanel

        # 把控件按 (row, col) 归类
        rows_map = {}
        for ctrl in p.Controls:
            try:
                pos = p.GetPositionFromControl(ctrl)
            except:
                continue
            r, c = pos.Row, pos.Column
            rows_map.setdefault(r, {})[c] = ctrl

        def _txt(ctrl):
            try:
                return unicode(getattr(ctrl, "Text", u"") or u"")
            except:
                return u""

        out = []
        for r in sorted(rows_map.keys()):
            cols = rows_map[r]

            pass_cb = cols.get(3, None)
            fail_cb = cols.get(4, None)

            # 只有存在复选框的行才是数据行（标题/分隔/大标题都没有复选框，会被跳过）
            has_checkbox = (
                (pass_cb is not None and pass_cb.GetType().Name == "CheckBox") or
                (fail_cb is not None and fail_cb.GetType().Name == "CheckBox")
            )
            if not has_checkbox:
                continue

            item   = _txt(cols.get(0, None))
            value  = _txt(cols.get(1, None))

            # 直接读第2列图标得到自动判别
            status_ctrl = cols.get(2, None)
            auto_res = self._auto_from_status_icon(status_ctrl) if status_ctrl is not None else u""

            # 最终结果以复选框为准（你已保证互斥且必勾）
            is_pass = False
            try:
                is_pass = bool(pass_cb is not None and pass_cb.Checked)
            except:
                is_pass = False
            final_res = "PASS" if is_pass else "FAIL"

            # Prompt：无条件读取第 5 列，有就写、没有就空
            prompt_text = _txt(cols.get(5))
            prompt_text = prompt_text if prompt_text.strip() else u""

            out.append((item, value, auto_res, final_res, prompt_text))

        return out
    
    def _compute_summary(self, rows):
        # rows 现为 5 列(… , Result, Prompt)，仍按“倒数第二列/最后一列中 Result”统计
        total = len(rows)
        passed = sum(1 for r in rows if len(r) >= 4 and r[-2] == "PASS") \
                if (len(rows) > 0 and len(rows[0]) == 5) else \
                sum(1 for r in rows if len(r) > 0 and r[-1] == "PASS")
        failed = total - passed
        pr = (float(passed) / total) if total else 0.0
        fr = 1.0 - pr if total else 0.0
        return total, passed, failed, pr, fr


    def _ensure_dir(self, path):
        if not IO.Directory.Exists(path):
            IO.Directory.CreateDirectory(path)

    def _default_base_dir(self):
        # e.g., C:\Users\<user>\Documents\PlanCheckReports
        #doc = Environment.GetFolderPath(SpecialFolder.MyDocuments)
        #return IO.Path.Combine(doc, "PlanCheckReports")
        return IO.Path.Combine(Environment.GetFolderPath(SpecialFolder.MyDocuments), "PlanCheckReports")

    def _csv_escape(self, cell, delimiter=u","):
        s = unicode(cell or u"").replace(u'"', u'""')
        if (delimiter in s) or ("\n" in s) or ("\r" in s) or (u'"' in s):
            s = u'"' + s + u'"'
        return s

    def _write_csv_with_header(self, path, operator_id, rows, delimiter=u",", encoding="utf-8-sig"):
        """
        CSV format (UTF-8 with BOM for Excel):
        OperatorID,<id>
        ExportTime,YYYY-MM-DD HH:MM:SS
        TotalItems,<n>
        Passed,<n>
        Failed,<n>
        PassRate,xx.xx%
        FailRate,xx.xx%

        Item,Value,Result
        ...
        """
        total, passed, failed, pr, fr = self._compute_summary(rows)
        with codecs.open(path, "w", encoding) as f:
            def wline(cols):
                f.write(delimiter.join(self._csv_escape(c, delimiter) for c in cols) + u"\n")
            # metadata
            wline(["OperatorID", operator_id])
            wline(["ExportTime", DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss")])
            elapsed = getattr(self, "_last_check_elapsed_sec", None)
            if isinstance(elapsed, (int, float)):
                wline(["ExecutionTimeSeconds", "{:.2f}".format(elapsed)])
            else:
                wline(["ExecutionTimeSeconds", "N/A"])
            wline(["TotalItems", str(total)])
            wline(["Passed", str(passed)])
            wline(["Failed", str(failed)])
            wline(["PassRate", "{:.2f}%".format(pr * 100.0)])
            wline(["FailRate", "{:.2f}%".format(fr * 100.0)])
            f.write(u"\n")
            # table
            wline(["Item", "Value", "AutoResult", "Result", "Prompt"])
            for item, value, auto_res, final_res, prompt_text in rows:
                wline([item, value, auto_res, final_res, prompt_text])

    def onCheckClicked(self, sender, e):
        if not getattr(self, "_expanded_once", False):
            h_max = Screen.PrimaryScreen.WorkingArea.Height
            target_h = min(self.expanded_size.Height, h_max - 40)  # 超屏保护

            self.SuspendLayout()
            try:
                self.Size = Size(self.expanded_size.Width, target_h)
                self._expanded_once = True
                # 可选：改完尺寸后居中
                # self.CenterToScreen()
            finally:
                self.ResumeLayout()

            wa = Screen.FromControl(self).WorkingArea
            # 重新居中
            new_x = wa.Left + (wa.Width - self.Width) // 2
            new_y = wa.Top + (wa.Height - self.Height) // 2
            self.Location = Point(new_x, new_y)

        # === 显示忙碌遮罩===
        self.show_busy(
                        "Processing... Please wait."
                        "\nIt may take about 1-2 minutes,"
                        "\nand longer if ROI simplification check is enabled."
                        "\nIf the program appears unresponsive, please do NOT close this window."
                    )

        t_start = DateTime.Now
        self._last_auto_elapsed_sec = None

        try:
            case = get_current("Case")
            patient = get_current("Patient")
            if not patient:
                self.patientInfoPanel.Controls.Clear()
            else:
                self.DisplayAllModules(patient, case)  # ⬅️ 这一步很耗时

                # “自动导出” 两行 
                rows_auto = self._collect_auto_records()

                try:
                    self._last_auto_elapsed_sec = float((DateTime.Now - t_start).TotalSeconds)
                except:
                    self._last_auto_elapsed_sec = None

                self._last_check_elapsed_sec = self._last_auto_elapsed_sec
                try:
                    self._auto_export_after_check(rows_auto)
                except Exception as ex:
                    self.hide_busy()
                    MessageBox.Show(
                        u"Auto export failed, but check results were generated.\n\n{}".format(unicode(ex)),
                        "Plan Check",
                        MessageBoxButtons.OK,
                        MessageBoxIcon.Warning
                    )
        finally:

            # === 无论成功失败都关闭遮罩 ===
            self.hide_busy()

    # ============ Print button handler inside PlanCheckWindow ============
    def onPrintClicked(self, sender, e):
        try:
            self.Cursor = Cursors.WaitCursor

            # 1) 收集明细（你已保证每行必有 Pass/Fail 二选一）
            rows = self._collect_final_records()
            if not rows:
                MessageBox.Show("No records to export.", "Plan Check",
                                MessageBoxButtons.OK, MessageBoxIcon.Warning)
                return

            # 2) 弹窗：Operator ID + Save path（Save path 可空）
            base_dir = self._default_base_dir()
            dlg = PrintExportDialog(base_dir)
            if dlg.ShowDialog(self) != DialogResult.OK:
                return

            # —— 统一命名：operator_id —— 
            operator_id = (dlg.txt_id.Text if hasattr(dlg, 'txt_id') else dlg.operator_id or u"").strip()

            # 3) 确定保存目录（未填则走默认目录）
            save_dir = dlg.SaveDir or base_dir
            self._ensure_dir(save_dir)

            # 4) 取 PatientID（优先用在 DisplayAllModules 冻结的缓存；没有再兜底读一次）
            patient_id_cached = getattr(self, "_export_patient_id", None)
            if patient_id_cached:
                patient_id = patient_id_cached
            else:
                pid_raw = getattr(getattr(self, "currentPatient", None), "PatientID", None) or u"UnknownID"
                patient_id = self._sanitize_filename(pid_raw)

            # 5) 生成文件名：<OperatorID>_<PatientID>_<time>.csv
            timestamp = DateTime.Now.ToString("yyyy-MM-dd_HH-mm-ss")
            fname = (u"{}_{}_{}.csv".format(operator_id, patient_id, timestamp)
                     if operator_id else
                     u"{}_{}.csv".format(patient_id, timestamp))
            path  = IO.Path.Combine(save_dir, fname)

            # 6) 写 CSV（含 metadata + 明细；UTF-8 with BOM）
            self._write_csv_with_header(path, operator_id, rows, delimiter=u",", encoding="utf-8-sig")

            # 7) 成功提示
            MessageBox.Show(u"Report exported successfully:\n{}".format(path),
                            "Plan Check", MessageBoxButtons.OK, MessageBoxIcon.Information)

        except Exception as ex:
            try:
                MessageBox.Show(u"Export failed:\n{}".format(unicode(ex)),
                                "Plan Check", MessageBoxButtons.OK, MessageBoxIcon.Error)
            except:
                MessageBox.Show("Export failed (exception cannot be displayed).",
                                "Plan Check", MessageBoxButtons.OK, MessageBoxIcon.Error)
        finally:
            self.Cursor = Cursors.Default

def main():
    Application.EnableVisualStyles()
    Application.Run(PlanCheckWindow())

if __name__ == "__main__":
    main()
