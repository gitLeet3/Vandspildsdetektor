import json
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from flask import Flask, send_file
import io
import datetime
import re

app = Flask(__name__)

# Funktion til at læse data fra fil
def read_data_from_file(file_path):
    data = []
    with open(file_path, 'r', encoding='utf-8') as file:
        for line in file:
            if "Message received:" in line:
                json_data = line.split("Message received: sensor/temperature ")[1].strip()

                # Fjerner usynlige karakterer
                json_data = json_data.encode('utf-8').decode('utf-8').strip()

                # Fix til malforme "Temp_diff":, ved at fjerne ekstra komma
                json_data = re.sub(r'"Temp_diff":,\s*', '"Temp_diff": ', json_data)

                # Fix manglende komma før "Leakage"
                json_data = re.sub(r'("Temp_diff":\s*[\d.]+)\s*("Leakage")', r'\1, \2', json_data)

                # Konverter `True` og `False` → `true` og `false` til valid JSON format
                json_data = json_data.replace("True", "true").replace("False", "false")

                try:
                    parsed_json = json.loads(json_data)
                except json.JSONDecodeError as e:
                    print(f"Error decoding JSON: {e} in line: {json_data}")
                    continue
                
                data.append(parsed_json)
    return data

# Path til fil med modtaget beskeder
file_path = "/home/ESP32/DATA/received_messages.txt"

@app.route('/image2')
def get_image():
    # Læs data fra fil
    data = read_data_from_file(file_path)

    # Konverterer timestamps til datetime objects
    for entry in data:
        entry["Timestamp"] = datetime.datetime.strptime(entry["Timestamp"], "%d-%m-%Y %H:%M")

    # Sorter data via timestamp for at sikre korrekt kronologisk rækkefølge.
    data.sort(key=lambda x: x["Timestamp"])

    # Udtræk filteret data til plotting
    dates = [entry["Timestamp"] for entry in data]
    temps_air = [entry["Temp_air"] for entry in data]
    temps_pipe = [entry["Temp_pipe"] for entry in data]
    temps_diff = [entry["Temp_diff"] for entry in data]
    leakages = [entry.get("Leakage", False) for entry in data]  # Ensure default False

    # Finder leakage start og leakage slut tider.
    leakage_start_times = []
    leakage_end_times = []
    leakage_start_dates = []
    leakage_end_dates = []
    is_leakage = False
    for i in range(1, len(leakages)):
        if not is_leakage and leakages[i]:  # Leakage starts
            leakage_start_times.append(dates[i].strftime('%H:%M'))
            leakage_start_dates.append(dates[i].strftime('%d-%m-%Y'))
            is_leakage = True
        elif is_leakage and not leakages[i]:  # Leakage ends
            leakage_end_times.append(dates[i].strftime('%H:%M'))
            leakage_end_dates.append(dates[i].strftime('%d-%m-%Y'))
            is_leakage = False

    # Handle case hvor leakage slut er det sidste data point
    if is_leakage:
        leakage_end_times.append(dates[-1].strftime('%H:%M'))
        leakage_end_dates.append(dates[-1].strftime('%d-%m-%Y'))

    # Indstillinger for plottet
    plt.figure(figsize=(15, 8))
    plt.plot(dates, temps_air, linestyle='-', label='Temperature Air')
    plt.plot(dates, temps_pipe, linestyle='-', label='Temperature Pipe')
    plt.plot(dates, temps_diff, linestyle='-', label='Temperature Difference')

    # Highlight af leakage events
    for i, leakage in enumerate(leakages):
        if leakage:
            plt.axvline(x=dates[i], color='r', linestyle='--', label='Leakage Detected' if i == 0 else "")

    # Set labels og title
    plt.xlabel('Time')
    plt.ylabel('Temperature (°C)')
    plt.title('Temperature Readings (All Time)')
    plt.legend()

    # Forbedring af x-axis format
    ax = plt.gca()

    # Sætter x-akse labels til større ticks = dagen og mindre ticks = hver anden time
    ax.xaxis.set_major_locator(mdates.DayLocator())  # Major ticks hver day
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%d-%m-%Y'))  # Vis dato
    ax.xaxis.set_minor_locator(mdates.HourLocator(interval=8))  # Minor ticks hver 8 time
    ax.xaxis.set_minor_formatter(mdates.DateFormatter('%H:%M'))

    # Roterer tekst på x-axis labels med 45 grader så det er lettere at læse
    plt.xticks(rotation=45)
    plt.grid(visible=True, which='both', linestyle='--', linewidth=0.5)  # Ensure minor gridlines show
    plt.tight_layout()

    # Justering af bundmarginaler for bedre læsbarhed af tekst
    plt.subplots_adjust(bottom=0.15)

    # Tillføjer leakage start og leakage end tider i bunden af plottet
    leakage_text = []
    for start_date, start_time, end_date, end_time in zip(leakage_start_dates, leakage_start_times, leakage_end_dates, leakage_end_times):
        leakage_text.append(f"Leakage started on {start_date} at {start_time} and ended on {end_date} at {end_time}")
    
    # Tilføjer figurtekst i bunden af plottet
    plt.figtext(0.1, 0.02, '\n'.join(leakage_text), wrap=True, horizontalalignment='left', fontsize=10)

    # Gemmer plottet til et BytesIO objekt
    img = io.BytesIO()
    plt.savefig(img, format='png', dpi=150)  # High resolution
    img.seek(0)

    return send_file(img, mimetype='image/png')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080)
