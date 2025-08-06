import numpy as np
import matplotlib.pyplot as plt

# Function to load EEG data from a text file
def load_eeg_data(file_path):
    try:
        # Load the data from a text file
        eeg_data = np.loadtxt(r'/home/eegproject/RIFANO')
        return eeg_data
    except Exception as e:
        print(f"Error loading EEG data: {e}")
        return None

# Function to compute and plot the frequency spectrum
def plot_frequency_spectrum(eeg_data, sample_rate):
    # Perform FFT (Fast Fourier Transform)
    fft_values = np.fft.fft(eeg_data)
    
    # Compute the frequencies corresponding to the FFT values
    fft_freqs = np.fft.fftfreq(len(eeg_data), d=1/sample_rate)
    
    # Take the absolute value of the FFT result (magnitude) and only keep positive frequencies
    positive_freqs = fft_freqs[:len(fft_values)//2]
    positive_fft_values = np.abs(fft_values)[:len(fft_values)//2]

    # Plot the frequency spectrum
    plt.figure(figsize=(10, 6))
    plt.plot(positive_freqs, positive_fft_values)
    plt.title("EEG Frequency Spectrum")
    plt.xlabel("Frequency (Hz)")
    plt.ylabel("Magnitude")
    plt.grid(True)
    plt.show()

# Main function to load data and plot
def main():
    # Path to the EEG data text file
    file_path = 'RIFANO.txt'  # Replace with your actual file path

    # Load EEG data from the text file
    eeg_data = load_eeg_data(file_path)
    
    if eeg_data is not None:
        # Define the sample rate (in Hz)
        sample_rate = 22 # Adjust to match the actual sample rate of your EEG data
        
        # Plot the frequency spectrum
        plot_frequency_spectrum(eeg_data, sample_rate)
    else:
        print("Failed to load EEG data.")

# Run the program
if _name_ == "_main_":
    main()