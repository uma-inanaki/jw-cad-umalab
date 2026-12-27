REM Jw3D 採取ツール  選択図形の生データを保存（図面は変更しません）
REM #jww
REM #cd
REM #h1
REM #e
@echo off
setlocal
rem ------------------------------------------------------------------
rem  Jw3D 採取ツール v2  --  JWC_TEMP.TXT を原本のまま保存する
rem
rem  1行目の REM は Jw_cad の外部変形一覧に「表示名」として出る。
rem  #jww を1行目に置くと表示名として消費され、宣言が読まれないため
rem  「JW外部変形用バッチファイルではありません」になる。
rem
rem  #cd : JWC_TEMP.TXT を この bat と同じフォルダに作らせる
rem  #h1 : 範囲選択で図形を読み込む
rem
rem  重要: 外部変形は「選択図形を戻り値で置き換える」仕組みのため、
rem        空の JWC_TEMP.TXT を返すと選択図形が消える。
rem        この bat は必ず he レコード(エラー通知)を書き戻して
rem        Jw_cad 側の処理を中断させ、図面を一切変更しない。
rem ------------------------------------------------------------------

set "SRC=JWC_TEMP.TXT"
if not exist "%SRC%" set "SRC=%~dp0JWC_TEMP.TXT"

if not exist "%SRC%" (
  >JWC_TEMP.TXT echo he Jw3D: JWC_TEMP.TXT が見つかりません。
  goto :EOF
)

copy /y "%SRC%" "%~dp0JW3D_CAPTURE.TXT" >nul

>"%SRC%" echo he Jw3D: 採取しました。JW3D_CAPTURE.TXT を確認してください。
endlocal
