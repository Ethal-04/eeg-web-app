import numpy as np
from scipy import signal
from scipy.fft import fft, fftfreq

def filter_eeg_signal(eeg_data, fs=250, band=(0.5, 100), notch_enable=False, notch_freq=50):
    """
    Filter EEG signal with bandpass and optional notch filter
    
    Parameters:
    eeg_data: array-like, EEG signal data
    fs: int, sampling frequency in Hz (default 250)
    band: tuple, (low_freq, high_freq) for bandpass filter
    notch_enable: bool, enable 50/60 Hz notch filter
    notch_freq: float, notch frequency (50 or 60 Hz)
    
    Returns:
    filtered_signal: filtered EEG data (single value for real-time)
    """
    
    # Convert to numpy array
    signal_data = np.array(eeg_data).flatten()
    
    # Handle single values or very short arrays
    if len(signal_data) < 27:  # Minimum for filter stability
        return float(signal_data[-1]) if len(signal_data) > 0 else 0.0
    
    # Bandpass filter design
    low_freq, high_freq = band
    
    # Ensure frequencies are within valid range
    nyquist = fs / 2
    low_freq = max(0.1, min(low_freq, nyquist - 1))
    high_freq = max(low_freq + 0.1, min(high_freq, nyquist - 1))
    
    try:
        # Design Butterworth bandpass filter
        if low_freq >= high_freq - 0.1:
            # If frequencies are too close, use highpass only
            sos = signal.butter(4, low_freq / nyquist, btype='high', output='sos')
        else:
            # Normal bandpass filter
            sos = signal.butter(4, [low_freq / nyquist, high_freq / nyquist], 
                               btype='band', output='sos')
        
        # Apply bandpass filter
        filtered_signal = signal.sosfilt(sos, signal_data)
        
        # Apply notch filter if enabled
        if notch_enable:
            # Design notch filter for power line interference
            Q = 30  # Quality factor
            w0 = notch_freq / nyquist
            if w0 < 0.99:  # Ensure valid frequency
                notch_sos = signal.iirnotch(w0, Q, output='sos')
                filtered_signal = signal.sosfilt(notch_sos, filtered_signal)
            
    except Exception as e:
        print(f"Filter error: {e}")
        return float(signal_data[-1])
    
    # Return the last filtered value for real-time display
    return float(filtered_signal[-1])

def compute_power_spectrum(eeg_data, fs=250, nperseg=256):
    """
    Compute power spectral density of EEG signal
    
    Parameters:
    eeg_data: array-like, EEG signal data
    fs: int, sampling frequency
    nperseg: int, length of each segment for PSD calculation
    
    Returns:
    frequencies, power_density
    """
    
    signal_data = np.array(eeg_data).flatten()
    
    if len(signal_data) < nperseg:
        return np.array([]), np.array([])
    
    try:
        frequencies, psd = signal.welch(signal_data, fs=fs, nperseg=nperseg)
        return frequencies, psd
    except Exception as e:
        print(f"PSD computation error: {e}")
        return np.array([]), np.array([])

def extract_frequency_bands(eeg_data, fs=250):
    """
    Extract power in different EEG frequency bands
    
    Parameters:
    eeg_data: array-like, EEG signal data
    fs: int, sampling frequency
    
    Returns:
    dict with power in different bands
    """
    
    bands = {
        'delta': (0.5, 4),
        'theta': (4, 8),
        'alpha': (8, 13),
        'beta': (13, 30),
        'gamma': (30, 100)
    }
    
    freqs, psd = compute_power_spectrum(eeg_data, fs)
    
    if len(freqs) == 0:
        return {band: 0.0 for band in bands}
    
    band_powers = {}
    
    for band_name, (low_freq, high_freq) in bands.items():
        # Find frequency indices
        idx_low = np.argmax(freqs >= low_freq)
        idx_high = np.argmax(freqs >= high_freq)
        
        if idx_high == 0:
            idx_high = len(freqs)
        
        # Calculate average power in band
        if idx_high > idx_low:
            band_power = np.mean(psd[idx_low:idx_high])
        else:
            band_power = 0.0
        
        band_powers[band_name] = float(band_power)
    
    return band_powers

def detect_artifacts(eeg_data, fs=250, threshold_std=3.0):
    """
    Simple artifact detection based on amplitude threshold
    
    Parameters:
    eeg_data: array-like, EEG signal data
    fs: int, sampling frequency
    threshold_std: float, threshold in standard deviations
    
    Returns:
    bool, True if artifact detected
    """
    
    signal_data = np.array(eeg_data).flatten()
    
    if len(signal_data) < 10:
        return False
    
    # Calculate rolling statistics
    mean_val = np.mean(signal_data)
    std_val = np.std(signal_data)
    
    # Check if recent samples exceed threshold
    recent_samples = signal_data[-10:]  # Last 10 samples
    
    for sample in recent_samples:
        if abs(sample - mean_val) > threshold_std * std_val:
            return True
    
    return False

def apply_real_time_filter(eeg_buffer, new_sample, filter_state=None):
    """
    Apply real-time filtering with state preservation
    
    Parameters:
    eeg_buffer: array-like, current EEG buffer
    new_sample: float, new incoming sample
    filter_state: dict, filter state information
    
    Returns:
    filtered_sample, updated_filter_state
    """
    
    # Add new sample to buffer
    updated_buffer = np.roll(eeg_buffer, -1)
    updated_buffer[-1] = new_sample
    
    # Apply filtering
    if filter_state is None:
        filter_state = {'initialized': False}
    
    # For real-time, we typically just return the filtered result
    # State management would be more complex for true real-time IIR filters
    filtered_sample = filter_eeg_signal(updated_buffer)
    
    filter_state['initialized'] = True
    
    return float(filtered_sample), filter_state

def design_filter_bank(fs=250):
    """
    Design a bank of filters for different EEG bands
    
    Parameters:
    fs: int, sampling frequency
    
    Returns:
    dict with filter coefficients for each band
    """
    
    bands = {
        'delta': (0.5, 4),
        'theta': (4, 8),
        'alpha': (8, 13),
        'beta': (13, 30),
        'gamma': (30, 100),
        'raw': (0.5, 100)
    }
    
    filter_bank = {}
    nyquist = fs / 2
    
    for band_name, (low_freq, high_freq) in bands.items():
        try:
            # Ensure valid frequency range
            low_norm = max(0.01, low_freq / nyquist)
            high_norm = min(0.99, high_freq / nyquist)
            
            if low_norm >= high_norm:
                # Use highpass filter
                sos = signal.butter(4, low_norm, btype='high', output='sos')
            else:
                # Use bandpass filter
                sos = signal.butter(4, [low_norm, high_norm], btype='band', output='sos')
            
            filter_bank[band_name] = sos
            
        except Exception as e:
            print(f"Error designing filter for {band_name}: {e}")
            filter_bank[band_name] = None
    
    return filter_bank

def filter_with_precomputed_coefficients(eeg_data, filter_coeffs, notch_enable=False, notch_freq=50, fs=250):
    """
    Apply filtering using precomputed filter coefficients
    
    Parameters:
    eeg_data: array-like, EEG signal data
    filter_coeffs: SOS filter coefficients
    notch_enable: bool, apply notch filter
    notch_freq: float, notch frequency
    fs: int, sampling frequency
    
    Returns:
    filtered signal value
    """
    
    signal_data = np.array(eeg_data).flatten()
    
    if len(signal_data) < 27 or filter_coeffs is None:
        return float(signal_data[-1]) if len(signal_data) > 0 else 0.0
    
    try:
        # Apply bandpass filter
        filtered_signal = signal.sosfilt(filter_coeffs, signal_data)
        
        # Apply notch filter if requested
        if notch_enable:
            nyquist = fs / 2
            w0 = notch_freq / nyquist
            if w0 < 0.99:
                Q = 30
                notch_sos = signal.iirnotch(w0, Q, output='sos')
                filtered_signal = signal.sosfilt(notch_sos, filtered_signal)
        
        return float(filtered_signal[-1])
        
    except Exception as e:
        print(f"Filtering error: {e}")
        return float(signal_data[-1])

# Utility functions for web application
def get_band_info():
    """Return information about EEG frequency bands"""
    return {
        'delta': {'range': '0.5-4 Hz', 'description': 'Deep sleep, unconscious'},
        'theta': {'range': '4-8 Hz', 'description': 'Drowsiness, meditation'},
        'alpha': {'range': '8-13 Hz', 'description': 'Relaxed awareness, eyes closed'},
        'beta': {'range': '13-30 Hz', 'description': 'Active concentration, alertness'},
        'gamma': {'range': '30-100 Hz', 'description': 'High-level cognitive processing'},
        'raw': {'range': '0.5-100 Hz', 'description': 'Full spectrum EEG signal'}
    }

def validate_eeg_signal(signal_value, min_val=-500, max_val=500):
    """
    Validate EEG signal is within reasonable physiological range
    
    Parameters:
    signal_value: float, EEG signal value
    min_val, max_val: float, acceptable range in microvolts
    
    Returns:
    bool, True if signal is valid
    """
    
    try:
        val = float(signal_value)
        return min_val <= val <= max_val and not np.isnan(val) and not np.isinf(val)
    except (TypeError, ValueError):
        return False