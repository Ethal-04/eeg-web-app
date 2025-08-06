#!/usr/bin/env python3
"""
Development Environment Setup Script for EEG Web Application
Automates the setup of the development environment
"""

import os
import sys
import subprocess
import venv
from pathlib import Path
import shutil
import json

class EEGDevSetup:
    def __init__(self):
        self.project_dir = Path(__file__).parent
        self.venv_dir = self.project_dir / 'eeg_env'
        self.requirements_installed = False
        
    def print_header(self, title):
        """Print a formatted header"""
        print(f"\n{'='*60}")
        print(f"  {title}")
        print(f"{'='*60}")
    
    def print_step(self, step, description):
        """Print a setup step"""
        print(f"\n[{step}] {description}")
        print("-" * 40)
    
    def check_python_version(self):
        """Check Python version compatibility"""
        self.print_step("1", "Checking Python version")
        
        if sys.version_info < (3, 7):
            print("❌ Error: Python 3.7 or higher is required!")
            print(f"Current version: {sys.version}")
            return False
        
        print(f"✅ Python {sys.version.split()[0]} - Compatible")
        return True
    
    def create_virtual_environment(self):
        """Create virtual environment"""
        self.print_step("2", "Setting up virtual environment")
        
        if self.venv_dir.exists():
            print(f"Virtual environment already exists at {self.venv_dir}")
            choice = input("Do you want to recreate it? (y/N): ").lower().strip()
            if choice in ['y', 'yes']:
                print("Removing existing virtual environment...")
                shutil.rmtree(self.venv_dir)
            else:
                print("✅ Using existing virtual environment")
                return True
        
        try:
            print(f"Creating virtual environment at {self.venv_dir}")
            venv.create(self.venv_dir, with_pip=True)
            print("✅ Virtual environment created successfully")
            return True
        except Exception as e:
            print(f"❌ Failed to create virtual environment: {e}")
            return False
    
    def get_venv_python(self):
        """Get the Python executable in the virtual environment"""
        if sys.platform == "win32":
            return self.venv_dir / 'Scripts' / 'python.exe'
        else:
            return self.venv_dir / 'bin' / 'python'
    
    def get_venv_pip(self):
        """Get the pip executable in the virtual environment"""
        if sys.platform == "win32":
            return self.venv_dir / 'Scripts' / 'pip.exe'
        else:
            return self.venv_dir / 'bin' / 'pip'
    
    def install_requirements(self):
        """Install Python requirements in virtual environment"""
        self.print_step("3", "Installing Python packages")
        
        requirements_file = self.project_dir / 'requirements.txt'
        if not requirements_file.exists():
            print("❌ requirements.txt not found!")
            return False
        
        pip_exe = self.get_venv_pip()
        
        try:
            # Upgrade pip first
            print("Upgrading pip...")
            subprocess.run([str(pip_exe), 'install', '--upgrade', 'pip'], 
                          check=True, capture_output=True, text=True)
            
            # Install requirements
            print("Installing project requirements...")
            result = subprocess.run([str(pip_exe), 'install', '-r', str(requirements_file)], 
                                  check=True, capture_output=True, text=True)
            
            print("✅ All packages installed successfully")
            self.requirements_installed = True
            return True
            
        except subprocess.CalledProcessError as e:
            print(f"❌ Failed to install requirements: {e}")
            print("Error output:", e.stderr)
            return False
    
    def install_optional_hardware_support(self):
        """Install optional hardware support packages"""
        self.print_step("4", "Hardware support (optional)")
        
        print("Hardware support packages are optional and only needed for")
        print("real EEG hardware (Raspberry Pi + ADS1115 ADC)")
        print("\nAvailable hardware packages:")
        print("- adafruit-circuitpython-ads1x15 (ADS1115 ADC support)")
        print("- adafruit-blinka (GPIO/I2C support)")
        
        choice = input("\nInstall hardware support packages? (y/N): ").lower().strip()
        
        if choice not in ['y', 'yes']:
            print("⏭️  Skipping hardware packages (can install later if needed)")
            return True
        
        pip_exe = self.get_venv_pip()
        hardware_packages = [
            'adafruit-circuitpython-ads1x15',
            'adafruit-blinka'
        ]
        
        try:
            for package in hardware_packages:
                print(f"Installing {package}...")
                subprocess.run([str(pip_exe), 'install', package], 
                              check=True, capture_output=True, text=True)
            
            print("✅ Hardware support packages installed")
            return True
            
        except subprocess.CalledProcessError as e:
            print(f"⚠️  Hardware package installation failed: {e}")
            print("This is normal if not running on Raspberry Pi")
            return True  # Don't fail setup for this
    
    def create_project_structure(self):
        """Create necessary project directories"""
        self.print_step("5", "Creating project structure")
        
        directories = [
            'templates',
            'static',
            'uploads', 
            'data',
            'logs',
            '.vscode'
        ]
        
        for directory in directories:
            dir_path = self.project_dir / directory
            dir_path.mkdir(exist_ok=True)
            print(f"✅ Created/verified directory: {directory}")
        
        return True
    
    def create_vscode_config(self):
        """Create VS Code configuration files"""
        self.print_step("6", "Setting up VS Code configuration")
        
        vscode_dir = self.project_dir / '.vscode'
        
        # Launch configuration
        launch_config = {
            "version": "0.2.0",
            "configurations": [
                {
                    "name": "EEG Web App",
                    "type": "python",
                    "request": "launch",
                    "program": "app.py",
                    "console": "integratedTerminal",
                    "env": {
                        "FLASK_ENV": "development"
                    },
                    "cwd": "${workspaceFolder}"
                },
                {
                    "name": "EEG App Launcher",
                    "type": "python",
                    "request": "launch", 
                    "program": "run_eeg_app.py",
                    "console": "integratedTerminal",
                    "args": ["--debug", "--host", "0.0.0.0"]
                }
            ]
        }
        
        # Settings configuration
        settings_config = {
            "python.defaultInterpreterPath": str(self.get_venv_python()),
            "python.terminal.activateEnvironment": True,
            "files.associations": {
                "*.html": "html"
            },
            "emmet.includeLanguages": {
                "html": "html"
            }
        }
        
        try:
            with open(vscode_dir / 'launch.json', 'w') as f:
                json.dump(launch_config, f, indent=4)
            
            with open(vscode_dir / 'settings.json', 'w') as f:
                json.dump(settings_config, f, indent=4)
            
            print("✅ VS Code configuration files created")
            return True
            
        except Exception as e:
            print(f"⚠️  VS Code config creation failed: {e}")
            return True  # Don't fail setup for this
    
    def create_run_scripts(self):
        """Create convenient run scripts"""
        self.print_step("7", "Creating run scripts")
        
        # Windows batch script
        if sys.platform == "win32":
            bat_script = self.project_dir / 'run_eeg_app.bat'
            with open(bat_script, 'w') as f:
                f.write(f'@echo off\n')
                f.write(f'cd /d "{self.project_dir}"\n')
                f.write(f'"{self.get_venv_python()}" run_eeg_app.py %*\n')
                f.write(f'pause\n')
            print("✅ Created run_eeg_app.bat")
        
        # Unix shell script
        else:
            sh_script = self.project_dir / 'run_eeg_app.sh'
            with open(sh_script, 'w') as f:
                f.write(f'#!/bin/bash\n')
                f.write(f'cd "{self.project_dir}"\n')
                f.write(f'"{self.get_venv_python()}" run_eeg_app.py "$@"\n')
            
            # Make executable
            os.chmod(sh_script, 0o755)
            print("✅ Created run_eeg_app.sh")
        
        return True
    
    def verify_installation(self):
        """Verify the installation"""
        self.print_step("8", "Verifying installation")
        
        python_exe = self.get_venv_python()
        
        # Test import of main modules
        test_imports = [
            'flask', 'flask_socketio', 'numpy', 'pandas', 
            'scipy', 'openpyxl'
        ]
        
        for module in test_imports:
            try:
                result = subprocess.run(
                    [str(python_exe), '-c', f'import {module}; print(f"{module} OK")'],
                    check=True, capture_output=True, text=True
                )
                print(f"✅ {module}: OK")
            except subprocess.CalledProcessError:
                print(f"❌ {module}: FAILED")
                return False
        
        return True
    
    def print_next_steps(self):
        """Print next steps for the user"""
        self.print_header("🎉 Setup Complete!")
        
        print("Your EEG Web Application development environment is ready!")
        print("\n📋 Next Steps:")
        print("1. Open this folder in VS Code")
        print("2. Select the Python interpreter from the virtual environment")
        print("3. Run the application using one of these methods:")
        
        print("\n   Method 1 - VS Code:")
        print("   - Press F5 to start debugging")
        print("   - Or use Run > Start Debugging")
        
        print("\n   Method 2 - Command Line:")
        if sys.platform == "win32":
            print(f'   - Double-click: run_eeg_app.bat')
            print(f'   - Or run: {self.get_venv_python()} run_eeg_app.py')
        else:
            print(f'   - Run: ./run_eeg_app.sh')
            print(f'   - Or run: {self.get_venv_python()} run_eeg_app.py')
        
        print("\n   Method 3 - Direct Flask:")
        print(f'   - Run: {self.get_venv_python()} app.py')
        
        print("\n🌐 The web interface will be available at: http://localhost:5000")
        
        print("\n📚 File Structure:")
        print("   app.py              - Flask backend server")
        print("   eeg_filter.py       - Signal processing")
        print("   config.py           - Configuration")
        print("   templates/index.html - Web interface")
        print("   run_eeg_app.py      - Application launcher")
        
        print("\n💡 Tips:")
        print("   - The app starts in demo mode (no hardware required)")
        print("   - Import/export Excel files for data analysis")
        print("   - Use different frequency bands for filtering")
        print("   - Check the README.md for detailed documentation")
        
        if not self.requirements_installed:
            print("\n⚠️  Note: Some packages may need manual installation")
    
    def run_setup(self):
        """Run the complete setup process"""
        self.print_header("EEG Web Application - Development Setup")
        
        print("This script will set up your development environment for the")
        print("EEG Web Application with all necessary dependencies.")
        
        steps = [
            self.check_python_version,
            self.create_virtual_environment,
            self.install_requirements,
            self.install_optional_hardware_support,
            self.create_project_structure,
            self.create_vscode_config,
            self.create_run_scripts,
            self.verify_installation
        ]
        
        for step_func in steps:
            if not step_func():
                print(f"\n❌ Setup failed at step: {step_func.__name__}")
                return False
        
        self.print_next_steps()
        return True

def main():
    """Main setup function"""
    setup = EEGDevSetup()
    
    try:
        success = setup.run_setup()
        if success:
            print("\n🎉 Development environment setup completed successfully!")
        else:
            print("\n❌ Setup failed. Please check the errors above.")
            sys.exit(1)
    except KeyboardInterrupt:
        print("\n⏹️  Setup interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error during setup: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()