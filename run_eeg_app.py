#!/usr/bin/env python3
"""
EEG Web Application Launcher
Simplified launcher script for the EEG monitoring web application
"""

import os
import sys
import subprocess
import webbrowser
import time
import signal
from pathlib import Path

def check_python_version():
    """Check if Python version is compatible"""
    if sys.version_info < (3, 7):
        print("❌ Python 3.7 or higher is required!")
        print(f"Current version: {sys.version}")
        return False
    print(f"✅ Python version: {sys.version.split()[0]}")
    return True

def check_virtual_environment():
    """Check if running in virtual environment"""
    in_venv = hasattr(sys, 'real_prefix') or (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix)
    if in_venv:
        print("✅ Running in virtual environment")
    else:
        print("⚠️  Not running in virtual environment (recommended)")
    return True

def install_requirements():
    """Install required packages"""
    requirements_file = Path(__file__).parent / 'requirements.txt'
    
    if not requirements_file.exists():
        print("❌ requirements.txt not found!")
        return False
    
    print("📦 Installing requirements...")
    try:
        subprocess.run([sys.executable, '-m', 'pip', 'install', '-r', str(requirements_file)], 
                      check=True, capture_output=True, text=True)
        print("✅ Requirements installed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install requirements: {e}")
        print("Error output:", e.stderr)
        return False

def check_dependencies():
    """Check if all required packages are installed"""
    required_packages = [
        'flask', 'flask_socketio', 'numpy', 'pandas', 'scipy', 'openpyxl'
    ]
    
    missing_packages = []
    for package in required_packages:
        try:
            __import__(package)
        except ImportError:
            missing_packages.append(package)
    
    if missing_packages:
        print(f"❌ Missing packages: {', '.join(missing_packages)}")
        return False
    else:
        print("✅ All required packages are installed")
        return True

def create_directories():
    """Create necessary directories"""
    directories = ['templates', 'uploads', 'data', 'static']
    
    for directory in directories:
        dir_path = Path(__file__).parent / directory
        dir_path.mkdir(exist_ok=True)
    
    print("✅ Directories created/verified")

def check_files():
    """Check if all required files exist"""
    required_files = {
        'app.py': 'Flask backend server',
        'eeg_filter.py': 'Signal processing module',
        'config.py': 'Configuration file',
        'templates/index.html': 'Frontend web interface'
    }
    
    missing_files = []
    for file_path, description in required_files.items():
        if not (Path(__file__).parent / file_path).exists():
            missing_files.append(f"{file_path} ({description})")
    
    if missing_files:
        print("❌ Missing files:")
        for file in missing_files:
            print(f"   - {file}")
        return False
    else:
        print("✅ All required files present")
        return True

def start_application(host='localhost', port=5000, debug=False, auto_open=True):
    """Start the EEG web application"""
    
    print(f"\n🚀 Starting EEG Web Application...")
    print(f"   Host: {host}")
    print(f"   Port: {port}")
    print(f"   Debug: {debug}")
    print(f"   URL: http://{host}:{port}")
    print("\n" + "="*50)
    
    # Set environment variables
    env = os.environ.copy()
    env['FLASK_ENV'] = 'development' if debug else 'production'
    env['FLASK_HOST'] = host
    env['FLASK_PORT'] = str(port)
    
    # Start the application
    app_file = Path(__file__).parent / 'app.py'
    
    try:
        # Open browser after a short delay
        if auto_open:
            def open_browser():
                time.sleep(2)
                webbrowser.open(f'http://{host}:{port}')
            
            import threading
            threading.Thread(target=open_browser, daemon=True).start()
        
        # Run the Flask application
        subprocess.run([sys.executable, str(app_file)], env=env)
        
    except KeyboardInterrupt:
        print("\n⏹️  Application stopped by user")
    except Exception as e:
        print(f"❌ Failed to start application: {e}")
        return False
    
    return True

def main():
    """Main launcher function"""
    print("🧠 EEG Web Application Launcher")
    print("=" * 40)
    
    # Check system requirements
    if not check_python_version():
        sys.exit(1)
    
    check_virtual_environment()
    
    # Check/install dependencies
    if not check_dependencies():
        print("\n📦 Attempting to install missing packages...")
        if not install_requirements():
            print("❌ Failed to install requirements. Please run:")
            print("   pip install -r requirements.txt")
            sys.exit(1)
    
    # Check files and directories
    create_directories()
    if not check_files():
        print("❌ Please ensure all required files are present")
        sys.exit(1)
    
    # Parse command line arguments
    import argparse
    parser = argparse.ArgumentParser(description='EEG Web Application Launcher')
    parser.add_argument('--host', default='localhost', help='Host to bind to (default: localhost)')
    parser.add_argument('--port', type=int, default=5000, help='Port to bind to (default: 5000)')
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    parser.add_argument('--no-browser', action='store_true', help='Don\'t auto-open browser')
    
    args = parser.parse_args()
    
    # Start application
    success = start_application(
        host=args.host,
        port=args.port,
        debug=args.debug,
        auto_open=not args.no_browser
    )
    
    if not success:
        sys.exit(1)

if __name__ == "__main__":
    main()