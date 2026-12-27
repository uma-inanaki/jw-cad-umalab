REM #jww
REM #h0
REM #c ** Jw3D 採取ツール **  選択図形の生データを保存するだけです。図面は変更しません。
REM #e
@echo off
setlocal
rem ------------------------------------------------------------------
rem  Jw3D 採取ツール  --  JWC_TEMP.TXT を原本のまま保存する
rem
rem  重要: 外部変形は「選択図形を戻り値で置き換える」仕組みのため、
rem        空の JWC_TEMP.TXT を返すと選択図形が消えます。
rem        この bat は必ず he レコード(エラー通知)を書き戻して
rem        Jw_cad 側の処理を中断させ、図面を一切変更しません。
rem ------------------------------------------------------------------

set "SRC=JWC_TEMP.TXT"
if not exist "%SRC%" set "SRC=%~dp0JWC_TEMP.TXT"

if not exist "%SRC%" (
  >JWC_TEMP.TXT echo he Jw3D: JWC_TEMP.TXT が見つかりません。bat の置き場所を確認してください。
  goto :EOF
)

set "OUT=%~dp0JW3D_CAPTURE.TXT"
copy /y "%SRC%" "%OUT%" >nul

>"%SRC%" echo he Jw3D: 採取しました。JW3D_CAPTURE.TXT を開いて内容を確認してください。
endlocal
