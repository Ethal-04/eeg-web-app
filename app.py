from flask import Flask, render_template, jsonify, request, send_file
from flask_socketio import SocketIO, emit
import numpy as np
import pandas as pd
import time
import threading
import json
from datetime import datetime
import os
import logging
from eeg_filter import filter_eeg_signal
import io
from config import get_config, validate_config, detect_hardware, print_config_summary

# Load configuration
app_config = get_config()

# Hardware imports (optional)
HARDWARE_AVAILABLE = detect_hardware() and app_config.HARDWARE_MODE

# Flask app initialization
app = Flask(__name__)
app.config.from_object(app_config)
socketio = SocketIO(app, cors_allowed_origins="*")

# Setup logging
logging.basicConfig(
    level=getattr(logging, app_config.LOG_LEVEL),
    format=app_config.LOG_FORMAT,
    handlers=[
        logging.FileHandler(app_config.LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class EEGDataManager:
    def __init__(self):
        self.is_running = False
        self.is_demo_mode = not HARDWARE_AVAILABLE or app_config.DEMO_MODE_ENABLED
        self.current_band = app_config.DEFAULT_FREQUENCY_BAND
        self.notch_enabled = False
        self.sample_rate = app_config.SAMPLE_RATE
        
        # Data storage
        self.eeg_buffer = np.zeros(app_config.BUFFER_SIZE)
        self.full_eeg_data = []
        self.timestamps = []
        
        # Session management
        self.session_start_time = None
        self.max_session_duration = app_config.MAX_SESSION_DURATION
        
        # Imported data
        self.imported_data = None
        self.imported_index = 0
        self.is_playing_imported = False
        
        # Hardware initialization
        if HARDWARE_AVAILABLE and not self.is_demo_mode:
            try:
                import board
                import busio
                import adafruit_ads1x15.ads1115 as ADS
                from adafruit_ads1x15.analog_in import AnalogIn
                
                self.i2c = busio.I2C(board.SCL, board.SDA)
                self.ads = ADS.ADS1115(self.i2c, address=app_config.I2C_ADDRESS)
                self.ads.gain = app_config.ADS_GAIN
                self.eeg_channel = AnalogIn(self.ads, ADS.P0)
                logger.info("Hardware initialized successfully")
            except Exception as e:
                logger.error(f"Hardware initialization failed: {e}")
                self.is_demo_mode = True
        
        self.thread = None
        logger.info(f"EEG Manager initialized - Demo Mode: {self.is_demo_mode}")
        
    def get_eeg_sample(self):
        """Get a single EEG sample"""
        if self.is_playing_imported and self.imported_data is not None:
            if self.imported_index < len(self.imported_data):
                sample = self.imported_data[self.imported_index]
                self.imported_index += 1
                return sample
            else:
                self.stop_acquisition()
                return 0
                
        elif self.is_demo_mode:
            return self._generate_demo_signal()
        else:
            try:
                raw_voltage = self.eeg_channel.voltage
                # Convert to microvolts and apply any calibration
                return raw_voltage * 1e6 / app_config.EEG_AMPLIFICATION_GAIN if hasattr(app_config, 'EEG_AMPLIFICATION_GAIN') else raw_voltage * 1000
            except Exception as e:
                logger.error(f"Hardware read error: {e}")
                return 0
    
    def _generate_demo_signal(self):
        """Generate realistic EEG demo signal"""
        t = time.time() * 2 * np.pi
        
        # Get amplitude ranges from config
        demo_config = app_config.DEMO_SIGNAL_AMPLITUDE
        
        # Generate different frequency bands
        delta = np.random.uniform(*demo_config['delta']) * np.sin(2 * t + np.random.uniform(0, 2*np.pi))
        theta = np.random.uniform(*demo_config['theta']) * np.sin(6 * t + np.random.uniform(0, 2*np.pi))
        alpha = np.random.uniform(*demo_config['alpha']) * np.sin(10 * t + np.random.uniform(0, 2*np.pi))
        beta = np.random.uniform(*demo_config['beta']) * np.sin(20 * t + np.random.uniform(0, 2*np.pi))
        gamma = np.random.uniform(*demo_config['gamma']) * np.sin(50 * t + np.random.uniform(0, 2*np.pi))
        
        # Add noise
        noise = np.random.normal(0, demo_config['noise'])
        
        # Combine based on selected band
        low_freq, high_freq = self.current_band
        
        if high_freq <= 4:  # Delta
            signal = delta + noise
        elif low_freq >= 4 and high_freq <= 8:  # Theta
            signal = theta + noise
        elif low_freq >= 8 and high_freq <= 13:  # Alpha
            signal = alpha + noise
        elif low_freq >= 13 and high_freq <= 30:  # Beta
            signal = beta + noise
        elif low_freq >= 30:  # Gamma
            signal = gamma + noise
        else:  # Raw signal
            signal = 0.4*delta + 0.3*theta + 0.2*alpha + 0.1*beta + 0.05*gamma + noise
            
        return signal
    
    def data_acquisition_loop(self):
        """Main data acquisition loop"""
        emit_counter = 0
        emit_rate = max(1, self.sample_rate // app_config.WEBSOCKET_EMIT_RATE)
        
        while self.is_running:
            try:
                # Check session duration
                if (self.session_start_time and 
                    time.time() - self.session_start_time > self.max_session_duration):
                    logger.warning("Maximum session duration reached, stopping acquisition")
                    self.stop_acquisition()
                    break
                
                # Get new sample
                raw_sample = self.get_eeg_sample()
                timestamp = time.time()
                
                # Validate sample
                min_val, max_val = app_config.EEG_SIGNAL_RANGE
                if not (min_val <= raw_sample <= max_val):
                    logger.warning(f"Sample out of range: {raw_sample}")
                    raw_sample = np.clip(raw_sample, min_val, max_val)
                
                # Update buffer
                self.eeg_buffer = np.roll(self.eeg_buffer, -1)
                self.eeg_buffer[-1] = raw_sample
                
                # Apply filtering if buffer has enough samples
                if len(self.eeg_buffer) >= 27:
                    filtered_sample = filter_eeg_signal(
                        self.eeg_buffer, 
                        fs=self.sample_rate, 
                        band=self.current_band, 
                        notch_enable=self.notch_enabled,
                        notch_freq=app_config.NOTCH_FREQUENCY
                    )
                else:
                    filtered_sample = raw_sample
                
                # Store data
                self.full_eeg_data.append(filtered_sample)
                self.timestamps.append(timestamp)
                
                # Emit data to frontend (rate limited)
                if emit_counter % emit_rate == 0:
                    socketio.emit('eeg_data', {
                        'value': float(filtered_sample),
                        'timestamp': timestamp,
                        'raw_value': float(raw_sample),
                        'sample_count': len(self.full_eeg_data)
                    })
                
                emit_counter += 1
                time.sleep(1/self.sample_rate)
                
            except Exception as e:
                logger.error(f"Data acquisition error: {e}")
                time.sleep(0.1)
    
    def start_acquisition(self):
        """Start EEG data acquisition"""
        if not self.is_running:
            self.is_running = True
            self.session_start_time = time.time()
            
            if self.imported_data is not None:
                self.is_playing_imported = True
                self.imported_index = 0
                logger.info("Started playback of imported data")
            else:
                logger.info(f"Started EEG acquisition - Mode: {'Demo' if self.is_demo_mode else 'Hardware'}")
            
            self.thread = threading.Thread(target=self.data_acquisition_loop)
            self.thread.daemon = True
            self.thread.start()
            return True
        return False
    
    def stop_acquisition(self):
        """Stop EEG data acquisition"""
        self.is_running = False
        self.is_playing_imported = False
        self.session_start_time = None
        
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1)
        
        logger.info("EEG acquisition stopped")
        return True
    
    def set_filter_settings(self, band, notch_enabled):
        """Update filter settings"""
        self.current_band = band
        self.notch_enabled = notch_enabled
        logger.info(f"Filter settings updated - Band: {band}, Notch: {notch_enabled}")
        
    def import_data(self, file_path):
        """Import EEG data from Excel file"""
        try:
            if file_path.endswith('.csv'):
                df = pd.read_csv(file_path)
            else:
                df = pd.read_excel(file_path)
                
            if 'Amplitude' in df.columns:
                self.imported_data = df['Amplitude'].values
                self.imported_index = 0
                self.is_playing_imported = False
                
                # Validate imported data
                valid_data = []
                min_val, max_val = app_config.EEG_SIGNAL_RANGE
                for sample in self.imported_data:
                    if min_val <= sample <= max_val:
                        valid_data.append(sample)
                    else:
                        valid_data.append(np.clip(sample, min_val, max_val))
                
                self.imported_data = np.array(valid_data)
                logger.info(f"Imported {len(self.imported_data)} samples from {file_path}")
                return True, f"Imported {len(self.imported_data)} samples"
            else:
                return False, "No 'Amplitude' column found"
        except Exception as e:
            logger.error(f"Import error: {e}")
            return False, str(e)
    
    def export_data(self, file_path):
        """Export EEG data to Excel file"""
        try:
            if len(self.full_eeg_data) == 0:
                return False, "No data to export"
                
            df = pd.DataFrame({
                'Timestamp': self.timestamps,
                'Amplitude': self.full_eeg_data
            })
            
            if app_config.DATA_EXPORT_FORMAT == 'csv':
                df.to_csv(file_path.replace('.xlsx', '.csv'), index=False)
            else:
                df.to_excel(file_path, index=False)
                
            logger.info(f"Exported {len(self.full_eeg_data)} samples to {file_path}")
            return True, f"Exported {len(self.full_eeg_data)} samples"
        except Exception as e:
            logger.error(f"Export error: {e}")
            return False, str(e)
    
    def clear_imported_data(self):
        """Clear imported data"""
        self.imported_data = None
        self.imported_index = 0
        self.is_playing_imported = False
        logger.info("Imported data cleared")
        return True
    
    def get_status(self):
        """Get current system status"""
        return {
            'is_running': self.is_running,
            'is_demo_mode': self.is_demo_mode,
            'has_imported_data': self.imported_data is not None,
            'sample_count': len(self.full_eeg_data),
            'hardware_available': HARDWARE_AVAILABLE,
            'session_duration': int(time.time() - self.session_start_time) if self.session_start_time else 0,
            'current_band': self.current_band,
            'notch_enabled': self.notch_enabled,
            'sample_rate': self.sample_rate
        }

# Global EEG manager instance
eeg_manager = EEGDataManager()

# Routes
@app.route('/')
def index():
    return render_template('index.html', config=app_config)

@app.route('/api/status')
def get_status():
    return jsonify(eeg_manager.get_status())

@app.route('/api/config')
def get_app_config():
    """Get application configuration for frontend"""
    return jsonify({
        'frequency_bands': app_config.FREQUENCY_BANDS,
        'sample_rate': app_config.SAMPLE_RATE,
        'channels': app_config.DIFFERENTIAL_CHANNELS,
        'active_channel': app_config.ACTIVE_CHANNEL,
        'notch_frequency': app_config.NOTCH_FREQUENCY,
        'max_data_points': app_config.MAX_DATA_POINTS,
        'chart_update_rate': app_config.CHART_UPDATE_RATE
    })

@app.route('/api/start', methods=['POST'])
def start_acquisition():
    success = eeg_manager.start_acquisition()
    return jsonify({'success': success})

@app.route('/api/stop', methods=['POST'])
def stop_acquisition():
    success = eeg_manager.stop_acquisition()
    return jsonify({'success': success})

@app.route('/api/settings', methods=['POST'])
def update_settings():
    data = request.get_json()
    
    # Parse band selection using config
    band_name = data.get('band', 'raw')
    if band_name in app_config.FREQUENCY_BANDS:
        band = app_config.FREQUENCY_BANDS[band_name]['range']
    else:
        band = app_config.DEFAULT_FREQUENCY_BAND
    
    notch_enabled = data.get('notch_filter', False)
    
    eeg_manager.set_filter_settings(band, notch_enabled)
    
    return jsonify({'success': True})

@app.route('/api/import', methods=['POST'])
def import_data():
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': 'No file uploaded'})
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'message': 'No file selected'})
    
    # Validate file type
    if not any(file.filename.lower().endswith(ext) for ext in app_config.ALLOWED_EXTENSIONS):
        return jsonify({'success': False, 'message': f'Allowed types: {", ".join(app_config.ALLOWED_EXTENSIONS)}'})
    
    try:
        # Create upload directory if it doesn't exist
        os.makedirs(app_config.UPLOAD_FOLDER, exist_ok=True)
        
        # Save temporarily
        temp_path = os.path.join(app_config.UPLOAD_FOLDER, 'temp_import.' + file.filename.split('.')[-1])
        file.save(temp_path)
        
        success, message = eeg_manager.import_data(temp_path)
        
        # Clean up
        os.remove(temp_path)
        
        return jsonify({'success': success, 'message': message})
    except Exception as e:
        logger.error(f"Import error: {e}")
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/export')
def export_data():
    try:
        if len(eeg_manager.full_eeg_data) == 0:
            return jsonify({'success': False, 'message': 'No data to export'})
        
        # Create Excel file in memory
        output = io.BytesIO()
        
        df = pd.DataFrame({
            'Timestamp': eeg_manager.timestamps,
            'Amplitude': eeg_manager.full_eeg_data
        })
        
        # Add metadata sheet
        metadata_df = pd.DataFrame({
            'Parameter': ['Sample Rate (Hz)', 'Total Samples', 'Duration (s)', 
                         'Frequency Band', 'Notch Filter', 'Recording Date'],
            'Value': [
                eeg_manager.sample_rate,
                len(eeg_manager.full_eeg_data),
                len(eeg_manager.full_eeg_data) / eeg_manager.sample_rate if len(eeg_manager.full_eeg_data) > 0 else 0,
                f"{eeg_manager.current_band[0]}-{eeg_manager.current_band[1]} Hz",
                "Enabled" if eeg_manager.notch_enabled else "Disabled",
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ]
        })
        
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='EEG_Data', index=False)
            metadata_df.to_excel(writer, sheet_name='Metadata', index=False)
        
        output.seek(0)
        
        filename = f'eeg_data_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        
        return send_file(
            io.BytesIO(output.read()),
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=filename
        )
    except Exception as e:
        logger.error(f"Export error: {e}")
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/clear-import', methods=['POST'])
def clear_import():
    success = eeg_manager.clear_imported_data()
    return jsonify({'success': success})

@app.route('/api/reset', methods=['POST'])
def reset_session():
    """Reset current session data"""
    try:
        if eeg_manager.is_running:
            eeg_manager.stop_acquisition()
        
        # Clear session data
        eeg_manager.full_eeg_data = []
        eeg_manager.timestamps = []
        eeg_manager.eeg_buffer = np.zeros(app_config.BUFFER_SIZE)
        
        logger.info("Session data reset")
        return jsonify({'success': True, 'message': 'Session reset successfully'})
    except Exception as e:
        logger.error(f"Reset error: {e}")
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/analysis/spectrum')
def get_spectrum_analysis():
    """Get frequency spectrum analysis of current data"""
    try:
        if len(eeg_manager.full_eeg_data) < 100:
            return jsonify({'success': False, 'message': 'Insufficient data for analysis'})
        
        from eeg_filter import compute_power_spectrum, extract_frequency_bands
        
        # Get recent data (last 1000 samples)
        recent_data = eeg_manager.full_eeg_data[-1000:]
        
        # Compute power spectrum
        freqs, psd = compute_power_spectrum(recent_data, eeg_manager.sample_rate)
        
        # Extract band powers
        band_powers = extract_frequency_bands(recent_data, eeg_manager.sample_rate)
        
        return jsonify({
            'success': True,
            'frequencies': freqs.tolist() if len(freqs) > 0 else [],
            'power_spectrum': psd.tolist() if len(psd) > 0 else [],
            'band_powers': band_powers
        })
    except Exception as e:
        logger.error(f"Spectrum analysis error: {e}")
        return jsonify({'success': False, 'message': str(e)})

# WebSocket events
@socketio.on('connect')
def handle_connect():
    logger.info('Client connected')
    emit('connected', {
        'data': 'Connected to EEG server',
        'config': {
            'sample_rate': app_config.SAMPLE_RATE,
            'frequency_bands': app_config.FREQUENCY_BANDS,
            'channels': app_config.DIFFERENTIAL_CHANNELS
        }
    })

@socketio.on('disconnect')
def handle_disconnect():
    logger.info('Client disconnected')

@socketio.on('request_status')
def handle_status_request():
    """Handle client status requests"""
    emit('status_update', eeg_manager.get_status())

# Error handlers
@app.errorhandler(404)
def not_found_error(error):
    return jsonify({'error': 'Not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Internal server error: {error}")
    return jsonify({'error': 'Internal server error'}), 500

@app.errorhandler(413)
def too_large_error(error):
    return jsonify({'error': 'File too large'}), 413

# Application startup
def initialize_app():
    """Initialize application with configuration validation"""
    try:
        validate_config()
        print_config_summary()
        
        # Create necessary directories
        os.makedirs(app_config.UPLOAD_FOLDER, exist_ok=True)
        os.makedirs('data', exist_ok=True)
        
        # Set max upload size
        app.config['MAX_CONTENT_LENGTH'] = app_config.MAX_UPLOAD_SIZE
        
        logger.info("Application initialized successfully")
        return True
    except Exception as e:
        logger.error(f"Application initialization failed: {e}")
        return False

if __name__ == '__main__':
    if initialize_app():
        logger.info(f"Starting EEG Web Application on {app_config.HOST}:{app_config.PORT}")
        socketio.run(
            app, 
            host=app_config.HOST, 
            port=app_config.PORT, 
            debug=app_config.DEBUG,
            allow_unsafe_werkzeug=True  # For development only
        )
    else:
        logger.error("Failed to initialize application")
        exit(1)