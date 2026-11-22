@echo off
echo ========================================================
echo Finalizing Physical Folder Rename: CustomJarvisConnector -> Nolan
echo ========================================================
echo.
echo Please ensure Antigravity IDE and running terminals in this folder are closed before running.
echo.
cd /d "C:\Users\hares\OneDrive\Desktop\CS_Projects"

:: 1. If Nolan is an existing junction, remove the junction
if exist "Nolan" (
    echo Removing temporary junction 'Nolan'...
    rmdir "Nolan"
)

:: 2. Rename physical directory
echo Renaming 'CustomJarvisConnector' to 'Nolan'...
ren "CustomJarvisConnector" "Nolan"
if errorlevel 1 (
    echo [ERROR] Could not rename folder. Make sure all IDEs, terminals, and background Python processes are closed.
    pause
    exit /b 1
)

:: 3. Create backward-compatible junction
echo Creating backward-compatible junction: CustomJarvisConnector -^> Nolan...
mklink /J "CustomJarvisConnector" "Nolan"

echo.
echo ========================================================
echo Physical directory is now 'C:\Users\hares\OneDrive\Desktop\CS_Projects\Nolan'!
echo Backward-compatibility link 'CustomJarvisConnector' preserved.
echo ========================================================
pause
