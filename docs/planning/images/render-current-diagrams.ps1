Add-Type -AssemblyName System.Drawing
$root = $PSScriptRoot
$script:dark=[System.Drawing.Brushes]::DarkSlateGray
$script:title=[System.Drawing.Font]::new('Microsoft JhengHei',27,[System.Drawing.FontStyle]::Bold)
$script:head=[System.Drawing.Font]::new('Microsoft JhengHei',20,[System.Drawing.FontStyle]::Bold)
$script:font=[System.Drawing.Font]::new('Microsoft JhengHei',16)
$script:small=[System.Drawing.Font]::new('Microsoft JhengHei',14)
$script:pen=[System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(72,96,126),3)
$script:pen.CustomEndCap=[System.Drawing.Drawing2D.AdjustableArrowCap]::new(5,6)
function NewCanvas($w,$h){$script:bitmap=[System.Drawing.Bitmap]::new($w,$h);$script:g=[System.Drawing.Graphics]::FromImage($bitmap);$g.Clear([System.Drawing.Color]::FromArgb(246,248,252));$g.SmoothingMode='AntiAlias'}
function Text($text,$x,$y,$font=$script:small){$g.DrawString($text,$font,$dark,[single]$x,[single]$y)}
function Box($x,$y,$w,$h,$title,$body,$color){$br=[System.Drawing.SolidBrush]::new([System.Drawing.ColorTranslator]::FromHtml($color));$g.FillRectangle($br,$x,$y,$w,$h);$g.DrawString($title,$head,$dark,[single]($x+16),[single]($y+12));$g.DrawString($body,$font,$dark,[System.Drawing.RectangleF]::new($x+16,$y+53,$w-32,$h-59));$br.Dispose()}
function Arrow($x,$y,$xx,$yy){$g.DrawLine($pen,$x,$y,$xx,$yy)}
function Route($points){$g.DrawLines($pen,[System.Drawing.Point[]]$points)}
function Save($name){$g.Dispose();$bitmap.Save((Join-Path $root $name),[System.Drawing.Imaging.ImageFormat]::Png);$bitmap.Dispose()}
NewCanvas 1800 2250
Text '通用系統架構｜經驗、習慣與流程' 45 25 $title
Text '目前規劃 v3｜所有箭頭單向單線；框架與快取細節仍為候選，不代表已實作。' 48 80
Box 530 130 740 110 '使用者／Chat／原 Session' '在原對話直接觸發；不是由 server 載入全文' '#E6E9EF'
Box 530 345 740 155 '主 Agent｜協調、判斷與核對' "讀取 skill、使用 session 上下文、按需委派`n自行組合 API；資料操作不必繞 CLI" '#EDE9FE'
Arrow 735 245 735 340;Text '任務／觸發' 570 280
Arrow 1060 340 1060 245;Text '結果回報' 1100 280
Box 35 345 365 155 '工具 skills｜操作指引' "主 Agent：6 個使用入口`nSubagent：萃取／分類／比對`n共用規範，不寫死推理順序" '#F3E8FF'
Arrow 405 415 525 415;Text '讀取' 430 380
Box 1395 345 370 155 'Subagent｜按需委派' "語意萃取、分類、比對`n回傳候選、理由與來源`n不直接寫 SQLite" '#F3E8FF'
Arrow 1275 395 1390 395;Text '委派' 1300 360
Arrow 1390 465 1275 465;Text '回傳' 1300 475
Box 35 660 365 165 '管理 CLI｜本機管理' "安裝、設定、檔案操作`n按需背景啟動／檢查服務`n已運行沿用，不做開機自啟" '#DBEAFE'
Route @([System.Drawing.Point]::new(580,505),[System.Drawing.Point]::new(580,575),[System.Drawing.Point]::new(215,575),[System.Drawing.Point]::new(215,655))
Text '僅需本機管理時呼叫' 220 540
Box 530 660 740 165 '本機 Python HTTP 服務' "FastAPI：查詢／保存 API、輸入與回傳格式驗證`nUvicorn：啟動並持續運行 HTTP server`n上述框架仍待確認；單程序管理快取／DB 為候選" '#DBEAFE'
Arrow 780 505 780 655;Text '直接 HTTP 資料請求' 610 605
Arrow 1080 655 1080 505;Text '結構化結果' 1110 575
Arrow 405 740 525 740;Text '確保就緒' 413 705
$border=[System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(140,160,180),2)
$g.DrawRectangle($border,460,855,1295,705)
Text '服務內共用核心與資料操作' 480 865
Box 530 910 740 140 'Python 核心｜固定規則' "範圍與結構驗證、精確去重、重送識別`n預期版本、交易、快取失效、同步安排`n語意理解仍交給 Agent／subagent" '#DBEAFE'
Arrow 900 830 900 905
Box 510 1130 420 125 '記憶體快取｜候選' "摘要／單筆查詢的衍生副本`n有容量上限；更新後失效" '#FEF3C7'
Box 1030 1130 660 125 '本機 SQLite｜唯一正式來源' "~/.hands/data/hands.sqlite`nmemories ＋ memory_revisions" '#DCFCE7'
Arrow 720 1055 720 1125;Text '查詢／失效' 535 1075
Arrow 1170 1055 1170 1125;Text '讀取／交易寫入' 1210 1075
Box 1030 1350 660 150 '同步模組｜自動處理' "保存成功後產生一致 SQLite 快照＋manifest`n在 hands-memory 專案 commit，再 push`n失敗待補推，不撤銷已保存成果" '#DBEAFE'
Arrow 1360 1260 1360 1345;Text '交易成功後安排' 1390 1290
Box 35 1350 830 150 '資料專案 Git｜版本快照，不是工作庫' "agents-neuron-hands-memory-v2/snapshots/`nhands.sqlite ＋ manifest.json → GitHub`n不直接提交正在寫入的 SQLite 或 WAL／SHM" '#DCFCE7'
Arrow 1025 1420 870 1420;Text 'commit／push' 880 1375
Text '查詢支線｜與上方元件架構共用同一服務與核心' 45 1610 $head
Box 40 1690 350 100 'Agent → HTTP API' '先確認服務就緒' '#EDE9FE'
Box 470 1690 350 100 '核心先驗證' '查詢條件與可讀範圍' '#DBEAFE'
Box 900 1690 350 100 '查記憶體快取' 'Key 含範圍與條件' '#FEF3C7'
Box 1380 1690 380 100 '命中：回傳摘要／內容' 'API → Agent；不查 SQLite' '#DCFCE7'
Arrow 395 1740 465 1740;Arrow 825 1740 895 1740;Arrow 1255 1740 1375 1740;Text '命中' 1285 1700
Box 900 1890 350 100 '未命中：查 SQLite' '只取得範圍內資料' '#DCFCE7'
Box 1380 1890 380 100 '回填快取 → 回傳' 'API → Agent' '#FEF3C7'
Arrow 1075 1795 1075 1885;Text '未命中' 1100 1825;Arrow 1255 1940 1375 1940
Text '保存契約' 45 2055 $head
Text '交易成功 → 失效相關單筆與全部搜尋快取 → 回傳保存結果；另自動安排一致快照、commit、push。' 45 2110 $font
Text '本機保存與遠端同步分開回報；同步排程／重試細節待定。Git 不負責合併多機各自修改的 SQLite。' 45 2160 $font
Save 'general-system-architecture-v3.png'
NewCanvas 1800 1830
Text '流程範例｜經驗、習慣與流程：萃取 → 比對 → 保存' 40 25 $title
Text 'v2｜單向單線；從舊 session 直接觸發。API 是資料入口，管理 CLI 僅在服務需啟動時使用。' 43 85
$xs=@(40,630,1220);$names=@('① 萃取｜語意理解','② 比對｜語意決策','③ 保存｜固定資料操作')
for($i=0;$i -lt 3;$i++){$g.FillRectangle([System.Drawing.Brushes]::White,$xs[$i],140,540,1160);Text $names[$i] ($xs[$i]+18) 160 $head}
Box 60 230 500 110 '主 Agent 在舊 session 讀 skill' '取得目前可用上下文；缺漏須說明' '#EDE9FE'
Box 60 420 500 120 '主 Agent 委派 subagent' '分段萃取經驗、習慣、流程／SOP' '#EDE9FE'
Box 60 620 500 120 'Subagent 回傳候選與來源' '保留背景、原因、做法與結果' '#F3E8FF'
Box 60 820 500 120 '主 Agent 整體核對' '跨段糾正、否定及後續決策；按需分類' '#EDE9FE'
Box 60 1110 500 100 '輸出 A：候選成果' '含來源、依據與適用條件' '#F3E8FF'
Arrow 310 345 310 415;Arrow 310 545 310 615;Arrow 310 745 310 815;Arrow 310 945 310 1105
Box 650 230 500 110 '主 Agent 接收候選 A' '依任務決定查找策略' '#F3E8FF'
Box 650 420 500 120 '直接呼叫 HTTP API' '查分類概覽／摘要／正文及目前版本' '#DBEAFE'
Box 650 620 500 120 '委派 subagent 語意比對' '新增、補充更新、略過或未解衝突' '#EDE9FE'
Box 650 820 500 120 '主 Agent 核對處置與內容' '更新沿用 ID，附預期版本及變更原因' '#EDE9FE'
Box 650 1110 500 100 '輸出 B：結構化保存請求' '略過與未解衝突另列，不覆蓋原成果' '#DBEAFE'
Arrow 900 345 900 415;Arrow 900 545 900 615;Arrow 900 745 900 815;Arrow 900 945 900 1105
Box 1240 230 500 110 '主 Agent 接收保存請求 B' '直接呼叫新增／更新 HTTP API' '#DBEAFE'
Box 1240 420 500 120 'Python 核心檢查' '結構、範圍、精確去重、重送、預期版本' '#DBEAFE'
Box 1240 620 500 120 'SQLite 同一交易保存' '目前成果＋版本歷史，全部成功才提交' '#DCFCE7'
Box 1240 820 500 120 '提交後失效快取、回覆結果' '主 Agent 讀回，分開回報成功與未完成' '#FEF3C7'
Box 1240 1110 500 100 '另安排自動快照與 Git 同步' '不是 AI 手動修改或上傳資料庫' '#DBEAFE'
Arrow 1490 345 1490 415;Arrow 1490 545 1490 615;Arrow 1490 745 1490 815;Arrow 1490 945 1490 1105
Arrow 580 1015 625 1015;Text 'A 交付至比對階段' 65 1000
Arrow 1170 1015 1215 1015;Text 'B 交付至保存階段' 655 1000
Text '作用關係：萃取輸出候選 A；比對輸出保存請求 B。無需寫入直接回報；版本衝突回比對重讀。' 45 1330 $font
Box 40 1420 1710 105 '保存後的自動同步' '本機 SQLite → 一致備份快照＋manifest → hands-memory Git commit → push' '#DCFCE7'
Arrow 1490 1305 1490 1415
Text '同步失敗：保留本機成果，記錄待補推；不將本機保存成功說成遠端同步成功。' 60 1560 $font
Text '先確保服務就緒：必要時 Agent 使用管理 CLI 按需啟動；服務已運行就沿用，不讓每筆資料請求繞 CLI。' 45 1640 $font
Text '此為流程範例，模型可依任務組合小操作；不代表每次都必須啟動全部 subagents。' 45 1700 $font
Text 'FastAPI＋Uvicorn 與具體快取策略仍是候選實現；圖示不是已實作或已驗收證據。' 45 1760 $small
Save 'distillation-three-stages-v2.png'
