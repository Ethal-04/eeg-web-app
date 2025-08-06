"""
Configuration file for EEG Web Application
Modify these settings according to your setup
"""

import os

class Config:
    # Flask Configuration
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'eeg_monitoring_secret_key_2024'
    DEBUG = os.environ.get('FLASK_DEBUG') or True
    
    # Server Configuration
    HOST = '0.0.0.0'  # Use '127.0.0.1' for localhost only
    PORT = 5000
    
    # EEG Acquisition Settings
    SAMPLE_RATE = 250  # Hz - EEG sampling frequency
    BUFFER_SIZE = 500  # Number of samples to keep in memory buffer
    MAX_DATA_POINTS = 1000  # Maximum data points for real-time chart
    
    # Hardware Configuration
    HARDWARE_MODE = False  # Set to True if using real ADS1115 hardware
    I2C_ADDRESS = 0x48  # Default ADS1115 I2C address
    ADS_GAIN = 1  # ADS1115 programmable gain (1 = +/-4.096V)
    
    # EEG Channel Configuration
    DIFFERENTIAL_CHANNELS = [
        "Fp1 - Fp2",  # Frontal (Active)
        "C3 - C4",    # Central (Inactive)  
        "O1 - O2",    # Occipital (Inactive)
        "T3 - T4"     # Temporal (Inactive)
    ]
    ACTIVE_CHANNEL = "Fp1 - Fp2"
    
    # Signal Processing Configuration
    DEFAULT_FREQUENCY_BAND = (0.5, 100)  # Hz - Default raw signal range
    NOTCH_FREQUENCY = 50  # Hz - Power line frequency (50Hz Europe, 60Hz USA)
    FILTER_ORDER = 4  # Butterworth filter order
    NOTCH_Q_FACTOR = 30  # Quality factor for notch filter
    
    # Frequency Band Definitions
    FREQUENCY_BANDS = {
        'raw': {
            'range': (0.5, 100),
            'name': 'Raw Signal',
            'description': 'Full spectrum EEG signal',
            'color': '#3498db'
        },
        'delta': {
            'range': (0.5, 4),
            'name': 'Delta',
            'description': 'Deep sleep, unconscious states',
            'color': '#9b59b6'
        },
        'theta': {
            'range': (4, 8),
            'name': 'Theta', 
            'description': 'Drowsiness, meditation, creativity',
            'color': '#e74c3c'
        },
        'alpha': {
            'range': (8, 13),
            'name': 'Alpha',
            'description': 'Relaxed awareness, eyes closed',
            'color': '#f39c12'
        },
        'beta': {
            'range': (13, 30),
            'name': 'Beta',
            'description': 'Active concentration, alertness',
            'color': '#27ae60'
        },
        'gamma': {
            'range': (30, 100),
            'name': 'Gamma',
            'description': 'High-level cognitive processing',
            'color': '#e67e22'
        }
    }
    
    # Data Storage Configuration
    DATA_EXPORT_FORMAT = 'xlsx'  # Export format: 'xlsx', 'csv'
    AUTO_EXPORT_INTERVAL = 300  # Seconds - 0 to disable auto-export
    MAX_SESSION_DURATION = 3600  # Seconds - Maximum recording session length
    
    # Demo Mode Configuration (when hardware not available)
    DEMO_MODE_ENABLED = True
    DEMO_SIGNAL_AMPLITUDE = {
        'delta': (5, 15),    # µV range
        'theta': (2, 10),
        'alpha': (1, 5),
        'beta': (0.5, 3),
        'gamma': (0.1, 1),
        'noise': 0.5         # Noise level
    }
    
    # Web Interface Configuration
    CHART_UPDATE_RATE = 50  # Milliseconds - How often to update the chart
    WEBSOCKET_EMIT_RATE = 20  # Samples per second to emit over WebSocket
    
    # Artifact Detection Configuration
    ARTIFACT_DETECTION_ENABLED = True
    ARTIFACT_THRESHOLD_STD = 3.0  # Standard deviations for artifact detection
    ARTIFACT_WINDOW_SIZE = 50  # Samples to analyze for artifacts
    
    # File Upload Configuration
    MAX_UPLOAD_SIZE = 16 * 1024 * 1024  # 16MB maximum upload size
    ALLOWED_EXTENSIONS = {'xlsx', 'xls', 'csv'}
    UPLOAD_FOLDER = 'uploads'
    
    # Data Validation Configuration
    EEG_SIGNAL_RANGE = (-500, 500)  # µV - Acceptable EEG signal range
    SAMPLING_JITTER_TOLERANCE = 0.1  # Acceptable timing variation (seconds)
    
    # Logging Configuration
    LOG_LEVEL = 'INFO'
    LOG_FILE = 'eeg_app.log'
    LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    # Development Configuration
    RELOAD_ON_CHANGE = True  # Auto-reload Flask app when files change
    PROFILING_ENABLED = False  # Enable performance profiling
    
class DevelopmentConfig(Config):
    """Development configuration"""
    DEBUG = True
    HARDWARE_MODE = False
    LOG_LEVEL = 'DEBUG'
    
class ProductionConfig(Config):
    """Production configuration"""
    DEBUG = False
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'production_secret_key_change_this'
    LOG_LEVEL = 'WARNING'
    RELOAD_ON_CHANGE = False
    
class HardwareConfig(Config):
    """Configuration for real hardware deployment"""
    HARDWARE_MODE = True
    DEMO_MODE_ENABLED = False
    HOST = '0.0.0.0'  # Allow network access
    
    # Hardware-specific settings
    I2C_BUS = 1  # I2C bus number on Raspberry Pi
    GPIO_POWER_PIN = 18  # GPIO pin for power control (optional)
    
    # Calibration settings
    ADC_REFERENCE_VOLTAGE = 4.096  # V
    EEG_AMPLIFICATION_GAIN = 1000  # Hardware amplifier gain
    
    # Safety settings
    MAX_ELECTRODE_IMPEDANCE = 10000  # Ohms
    SAFETY_CHECK_INTERVAL = 30  # Seconds

# Environment-based configuration selection
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'hardware': HardwareConfig,
    'default': DevelopmentConfig
}

def get_config():
    """Get configuration based on environment variable"""
    env = os.environ.get('FLASK_ENV', 'default')
    return config.get(env, config['default'])

# Hardware Detection
def detect_hardware():
    """Detect if EEG hardware is available"""
    try:
        import board
        import busio
        import adafruit_ads1x15.ads1115 as ADS
        
        # Try to initialize I2C and ADS1115
        i2c = busio.I2C(board.SCL, board.SDA)
        ads = ADS.ADS1115(i2c)
        return True
    except ImportError:
        print("Hardware libraries not installed")
        return False
    except Exception as e:
        print(f"Hardware not detected: {e}")
        return False

# Utility Functions
def validate_config():
    """Validate configuration settings"""
    config_obj = get_config()
    
    # Validate sample rate
    if not 1 <= config_obj.SAMPLE_RATE <= 1000:
        raise ValueError("Sample rate must be between 1-1000 Hz")
    
    # Validate frequency bands
    for band_name, band_info in config_obj.FREQUENCY_BANDS.items():
        low, high = band_info['range']
        if low >= high:
            raise ValueError(f"Invalid frequency range for {band_name}")
        if high > config_obj.SAMPLE_RATE / 2:
            raise ValueError(f"High frequency for {band_name} exceeds Nyquist limit")
    
    # Validate signal range
    min_val, max_val = config_obj.EEG_SIGNAL_RANGE
    if min_val >= max_val:
        raise ValueError("Invalid EEG signal range")
    
    print("Configuration validation passed")
    return True

def print_config_summary():
    """Print summary of current configuration"""
    config_obj = get_config()
    
    print("\n" + "="*50)
    print("EEG APPLICATION CONFIGURATION SUMMARY")
    print("="*50)
    print(f"Environment: {os.environ.get('FLASK_ENV', 'default')}")
    print(f"Debug Mode: {config_obj.DEBUG}")
    print(f"Hardware Mode: {config_obj.HARDWARE_MODE}")
    print(f"Host: {config_obj.HOST}:{config_obj.PORT}")
    print(f"Sample Rate: {config_obj.SAMPLE_RATE} Hz")
    print(f"Buffer Size: {config_obj.BUFFER_SIZE} samples")
    print(f"Active Channel: {config_obj.ACTIVE_CHANNEL}")
    print(f"Notch Filter: {config_obj.NOTCH_FREQUENCY} Hz")
    print(f"Demo Mode: {config_obj.DEMO_MODE_ENABLED}")
    print("="*50 + "\n")

if __name__ == "__main__":
    # Test configuration when run directly
    validate_config()
    print_config_summary()
    print(f"Hardware Available: {detect_hardware()}")