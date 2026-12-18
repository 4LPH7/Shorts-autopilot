@echo off
rem Machine-specific settings. install.bat (or the app's Setup tab) copies this to env.bat.
rem MPT_DIR = the folder where MoneyPrinterTurbo is installed.
set "MPT_DIR=D:\MPT"
rem No D: drive: keep it in your user folder instead.
if not exist D:\ set "MPT_DIR=%USERPROFILE%\MPT"
