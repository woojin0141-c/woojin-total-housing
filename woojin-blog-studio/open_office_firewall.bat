@echo off
chcp 65001 >nul
set "PS_SCRIPT=%~dp0open_office_firewall.ps1"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process powershell.exe -Verb RunAs -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',([char]34 + $env:PS_SCRIPT + [char]34))"
