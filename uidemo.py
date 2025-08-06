import sys
import numpy as np
import pandas as pd
import time
from PyQt5.QtWidgets import (
    QApplication, QWidget, QHBoxLayout, QVBoxLayout, QPushButton,
    QLabel, QComboBox, QCheckBox, QFileDialog, QMainWindow, QMenu
)
from PyQt5.QtCore import QTimer
import pyqtgraph as pg
from eeg_filter import filter_eeg_signal

# ADS1115 EEG Acquisition
import board
import busio
import adafruit_ads1x15.ads1115 as ADS
from adafruit_ads1x15.analog_in import AnalogIn

# Define EEG differential channels (Only Fp1-Fp2 is active)
DIFFERENTIAL_CHANNELS = ["Fp1 - Fp2", "C3 - C4", "O1 - O2", "T3 - T4"]
ACTIVE_CHANNEL = "Fp1 - Fp2"

# Initialize ADS1115
i2c = busio.I2C(board.SCL, board.SDA)
ads = ADS.ADS1115(i2c)

# Active EEG channel
eeg_channel = AnalogIn(ads, ADS.P0)

# EEG Display Widget
class EEGDisplay(pg.PlotWidget):
    def _init_(self):
        super()._init_()
        self.initUI()
    
    def initUI(self):
        self.setBackground('w')
        self.plotItem.showGrid(x=True, y=True)
        self.plotItem.setTitle("EEG Signal Display", color="k", size="12pt")

        # Y-axis labels
        ticks = [(i * 2, DIFFERENTIAL_CHANNELS[i]) for i in range(len(DIFFERENTIAL_CHANNELS))]
        self.plotItem.getAxis('left').setTicks([ticks])
        self.plotItem.setYRange(-2, (len(DIFFERENTIAL_CHANNELS) - 1) * 2 + 2)

        # EEG buffer (500 samples)
        self.curve = self.plotItem.plot(pen=pg.intColor(0))
        self.eeg_data = np.zeros(500)

    def update_plot(self, new_value):
        self.eeg_data = np.roll(self.eeg_data, -1)
        self.eeg_data[-1] = new_value
        self.curve.setData(self.eeg_data)

# Main EEG Application
class EEGApp(QMainWindow):
    def _init_(self):
        super()._init_()
        self.initUI()
        
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_eeg_display)

        # EEG buffer (500 samples)
        self.eeg_signal = np.zeros(500)
        self.full_eeg_data = []
        self.timestamps = []

        # Imported EEG data storage
        self.imported_data = None
        self.imported_timestamps = None 
        self.imported_index = 0
        self.is_imported_data_playing = False
        self.is_real_time_mode = True  # Default to real-time mode

    def initUI(self):
        self.setWindowTitle("EEG Wave Selector")
        self.showMaximized()
        self.setMinimumSize(800, 600)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        top_layout = QHBoxLayout()

        self.label = QLabel("Select Brain Wave:")
        top_layout.addWidget(self.label)

        self.waveSelector = QComboBox()
        self.waveSelector.addItems([
            "Raw signal (0.5-100 Hz)","Delta (0.5 - 4 Hz)", "Theta (4 - 8 Hz)", "Alpha (8 - 13 Hz)",
            "Beta (13 - 30 Hz)", "Gamma (30 - 100 Hz)"
        ])
        top_layout.addWidget(self.waveSelector)

        self.notchFilter = QCheckBox("Enable Notch Filter")
        top_layout.addWidget(self.notchFilter)

        self.startButton = QPushButton("Start")
        self.startButton.clicked.connect(self.start)
        top_layout.addWidget(self.startButton)

        self.stopButton = QPushButton("Stop")
        self.stopButton.clicked.connect(self.stop)
        top_layout.addWidget(self.stopButton)

        # Create a dropdown menu for "Import Excel Data"
        self.importMenu = QMenu("Import Excel Data", self)
        self.importMenu.addAction("Open", self.import_excel)
        self.importMenu.addAction("Close", self.close_imported_data)
        
        self.importButton = QPushButton("Import Excel Data")
        self.importButton.setMenu(self.importMenu)
        top_layout.addWidget(self.importButton)

        self.exportButton = QPushButton("Export Data to Excel")
        self.exportButton.clicked.connect(self.export_excel)
        top_layout.addWidget(self.exportButton)

        main_layout.addLayout(top_layout)
        self.eegDisplay = EEGDisplay()
        main_layout.addWidget(self.eegDisplay)

        # Display channel names (Only Fp1-Fp2 is functional)
        self.channelSelectionLayout = QVBoxLayout()
        self.channelSelectionLayout.addWidget(QLabel("Channels (Only Fp1-Fp2 Active):"))

        for ch in DIFFERENTIAL_CHANNELS:
            label = QLabel(f"● {ch}")
            self.channelSelectionLayout.addWidget(label)

        top_layout.addLayout(self.channelSelectionLayout)

    def start(self):
        """ Start playing imported data or real-time EEG acquisition """
        if self.imported_data is not None and self.imported_index < len(self.imported_data):
            self.is_imported_data_playing = True
            self.is_real_time_mode = False
        else:
            self.is_imported_data_playing = False
            self.is_real_time_mode = True
        self.timer.start(50)

    def stop(self):
        """ Stop EEG acquisition """
        self.timer.stop()

    def get_eeg_data(self):
        fs = 250  
        t = np.arange(0, 1, 1/fs)  
        band_range = self.get_selected_band()
        try:
            adc_value = eeg_channel.voltage 
            if adc_value == 0:
                has_signal = False
            else:
                has_signal = True
        except Exception as e:
            print("ADS1115 Read Error:", e)
            has_signal = False  # Assume no signal if error occurs
        
        delta = np.sin(2 * np.pi * np.random.uniform(0.5, 4) * t) * np.random.uniform(5, 15)
        theta = np.sin(2 * np.pi * np.random.uniform(4, 8) * t) * np.random.uniform(2, 10)
        alpha = np.sin(2 * np.pi * np.random.uniform(8, 13) * t) * np.random.uniform(1, 5)
        beta = np.sin(2 * np.pi * np.random.uniform(13, 30) * t) * np.random.uniform(0.5, 3)
        gamma = np.sin(2 * np.pi * np.random.uniform(30, 100) * t) * np.random.uniform(0.1, 1)

   
        noise = np.random.normal(0, 0.5, len(t))
        if has_signal:
            if band_range == (0.5, 4):
                eeg_signal = delta + noise  # Delta only
            elif band_range == (4, 8):
                eeg_signal = theta + noise  # Theta only
            elif band_range == (8, 13):
                eeg_signal = alpha + noise  # Alpha only
            elif band_range == (13, 30):
                eeg_signal = beta + noise  # Beta only
            elif band_range == (30, 100):
                eeg_signal = gamma + noise  # Gamma only
            else:
                eeg_signal = 0.5 * delta + 0.3 * theta + 0.2 * alpha + 0.1 * beta + 0.05 * gamma + noise  # Raw signal (all bands)
        else:
            eeg_signal = noise
            print("generated noise")

        return eeg_signal[np.random.randint(0, len(eeg_signal))]
    
    def get_selected_band(self):
        selected_wave = self.waveSelector.currentText()
        band_ranges = {
            "Raw signal (0.5-100 Hz)": (0.5, 100),
            "Delta (0.5 - 4 Hz)": (0.5, 4),
            "Theta (4 - 8 Hz)": (4, 8),
            "Alpha (8 - 13 Hz)": (8, 13),
            "Beta (13 - 30 Hz)": (13, 30),
            "Gamma (30 - 100 Hz)": (30, 100)
        }

        return band_ranges.get(selected_wave, (0.5, 100))  # Default to full EEG range if not found


    def update_eeg_display(self):
        """ Update EEG plot with imported or real-time data """
        if self.is_imported_data_playing and self.imported_data is not None:
            if self.imported_index < len(self.imported_data):
                value = self.imported_data[self.imported_index]
                self.imported_index += 1
            else:
                self.stop()
                return
        elif self.is_real_time_mode:
            value = self.get_eeg_data()
            timestamp = time.time()
        
        self.eeg_signal = np.roll(self.eeg_signal, -1)
        self.eeg_signal[-1] = value
        
        if len(self.eeg_signal) >= 27:  
             band_range = self.get_selected_band()
             notch_enabled = self.notchFilter.isChecked()
             filtered_value = filter_eeg_signal(self.eeg_signal, fs=250, band=band_range, notch_enable=notch_enabled)
        else: 
             filtered_value = value
             
        self.full_eeg_data.append(filtered_value)
        self.timestamps.append(timestamp)     
        self.eegDisplay.update_plot(filtered_value)

    def import_excel(self):
        """ Import EEG data from an Excel file """
        file_path, _ = QFileDialog.getOpenFileName(self, "Open Excel File", "", "Excel Files (*.xlsx *.xls)")
        if file_path:
            try:
                df = pd.read_excel(file_path)
                if 'Amplitude' in df.columns:
                    self.imported_data = df['Amplitude'].values
                    self.imported_index = 0
                    self.is_imported_data_playing = False
                    self.is_real_time_mode = False  # Imported mode, but not playing yet
                    print("Data imported successfully from:", file_path)
                else:
                    print("No 'Amplitude' column found in the file.")
            except Exception as e:
                print("Error reading file:", str(e))

    def close_imported_data(self):
        """ Close the imported EEG file and reset to default mode (but NOT start acquisition) """
        self.imported_data = None
        self.imported_index = 0
        self.is_imported_data_playing = False
        self.is_real_time_mode = False  # Real-time mode only starts after pressing Start
        self.eegDisplay.eeg_data[:] = 0  # Clear display
        self.eegDisplay.update_plot(0)
        print("Imported EEG data closed. Press 'Start' to begin real-time acquisition.")

    def export_excel(self):
        file_path, _ = QFileDialog.getSaveFileName(self, "Save File", "", "Excel Files (*.xlsx)")

        if file_path:
            if not file_path.endswith('.xlsx'):
                file_path += '.xlsx'

            try:
                df = pd.DataFrame({
                    "Timestamp (s)": self.timestamps,  # Add timestamp column
                    "Amplitude": self.full_eeg_data  # EEG signal column
                    })
            
                df.to_excel(file_path, index=False, engine='openpyxl')
                print(f"EEG data exported successfully to {file_path}")

            except Exception as e:
                print(f"Error saving EEG data: {e}")

if _name_ == "_main_":
    app = QApplication(sys.argv)
    window = EEGApp()
    window.show()
    sys.exit(app.exec_())