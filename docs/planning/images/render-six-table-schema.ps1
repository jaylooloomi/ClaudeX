Add-Type -AssemblyName System.Drawing
$out='D:/git/claudex/docs/planning/images/six-table-schema.png'
$b=[Drawing.Bitmap]::new(2000,1500);$g=[Drawing.Graphics]::FromImage($b);$g.Clear([Drawing.Color]::FromArgb(247,249,252));$g.SmoothingMode='AntiAlias'
$f=[Drawing.Font]::new('Microsoft JhengHei',16);$h=[Drawing.Font]::new('Microsoft JhengHei',23,[Drawing.FontStyle]::Bold);$t=[Drawing.Font]::new('Microsoft JhengHei',30,[Drawing.FontStyle]::Bold)
$ink=[Drawing.Brushes]::DarkSlateGray
function Txt($s,$x,$y){$g.DrawString($s,$f,$ink,[single]$x,[single]$y)}
function Box($x,$y,$w,$hh,$name,$body,$c){$br=[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($c));$g.FillRectangle($br,$x,$y,$w,$hh);$g.DrawString($name,$h,$ink,[single]($x+18),[single]($y+14));$g.DrawString($body,$f,$ink,[Drawing.RectangleF]::new($x+18,$y+67,$w-36,$hh-70));$br.Dispose()}
$p=[Drawing.Pen]::new([Drawing.Color]::FromArgb(67,91,125),3);$p.CustomEndCap=[Drawing.Drawing2D.AdjustableArrowCap]::new(5,6)
function Arr($x,$y,$xx,$yy){$g.DrawLine($p,$x,$y,$xx,$yy)}
$g.DrawString('六張表 Schema 關係圖｜討論版',$t,$ink,40,25)
Txt '箭頭：外鍵所在表 → 被引用表（多 → 一）；PK 主鍵，FK 外鍵，UK 唯一約束。' 45 85
Box 40 175 490 290 'domains｜領域' "PK  id`nUK  code（穩定代碼）`n      name（顯示名稱）`n      status（是否可用）" '#E0E7FF'
Box 700 175 590 540 'memories｜目前成果' "PK  id`nFK  domain_id → domains.id`n      title / kind`n      summary / keywords (JSON)`n      content_md / applies_when`n      basis / verification_status`n      status / current_revision / use_count`n      created_at / updated_at`n`n每筆一個主領域；可不限定領域。" '#DCFCE7'
Box 1460 175 500 365 'memory_relations｜成果關聯' "PK  id（候選）`nFK  from_memory_id → memories.id`nFK  to_memory_id → memories.id`n      relation_type`n`n例：規範 M002 源自經驗 M001`n同一成果可有多筆關聯。" '#FEF3C7'
Arr 695 300 535 300;Txt 'N → 1' 575 250
Arr 1455 340 1295 340;Txt 'from：N → 1' 1300 290
Arr 1455 450 1295 450;Txt 'to：N → 1' 1310 465
Box 40 900 490 350 'sources｜來源對話' "PK  id`n      agent_tool`n      session_id`n      session_title / agent_name（選填）`n`n工具＋session 的唯一範圍待驗證；`n不把完整對話存進此表。" '#DBEAFE'
Box 700 900 590 350 'memory_sources｜版本來源關聯' "PK  id（候選）`nFK  (memory_id, revision)`n      → memory_revisions`nFK  source_id → sources.id`n      locator（訊息位置，格式待定）`n`n每個版本可連多段對話／多個位置。" '#F3E8FF'
Box 1460 900 500 350 'memory_revisions｜完整版本' "PK  (memory_id, revision)`nFK  memory_id → memories.id`n      snapshot_json`n      change_reason`n      created_at`n`n同一成果的版本：1、2、3……" '#DCFCE7'
Arr 695 1090 535 1090;Txt 'N → 1' 575 1040
Arr 1295 1090 1455 1090;Txt '版本：N → 1' 1300 1040
Arr 1630 895 1190 720;Txt 'memory_id：N → 1' 1400 740
Txt '核心關係：成果 1:N 版本；版本 N:M 來源；成果 N:M 成果（關係有方向與類型）。' 45 1320
Txt '保存：更新目前成果＋新增版本＋保存該版本的全部來源關聯，在同一筆交易完成。' 45 1370
Txt '待定：欄位約束、領域空值語意、來源定位／唯一性、成果關聯的歷史保存。尚未建庫。' 45 1420
$g.Dispose();$b.Save($out,[Drawing.Imaging.ImageFormat]::Png);$b.Dispose()
