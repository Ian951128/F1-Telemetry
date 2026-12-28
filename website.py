import fastf1
fastf1.set_log_level("WARNING")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
import pandas as pd

import streamlit as st
st.set_page_config(page_title="F1 Telemetry", layout="wide")
st.title("F1 Telemetry Dashboard")


def find_fastest_lap(laps, driver):
    mask_lap = (laps["Driver"] == driver) & (laps["Deleted"] == False) & (laps["LapTime"].notna())
    specific_driver_laps=laps[mask_lap]
    if(specific_driver_laps.empty):
        return None
    else:
        driver_fastest_index = specific_driver_laps["LapTime"].idxmin()
        fastest_lap = laps.loc[driver_fastest_index]
        return fastest_lap

def select_driver(driver_list):
    while(True):
        driver = input("Driver abbreviation:").upper().strip()
        if(driver in driver_list):
            return driver
        else:
            print("Invalid driver name")

def plot_telemetry(fastest_lap, driver, color, axes):
    if(fastest_lap is not None):
        car_data = fastest_lap.get_car_data()
        car_data = car_data.add_distance()
        time = car_data["Time"].dt.total_seconds()
        speed = car_data["Speed"]
        distance = car_data["Distance"]
        throttle = car_data["Throttle"]
        brake = car_data["Brake"].astype(int)
        gear = car_data["nGear"]
        RPM = car_data["RPM"]
        axes[0].plot(distance, speed, label = driver, color = color)
        axes[1].plot(distance, throttle, label = driver, color = color)
        axes[2].step(distance, brake, where="post", label = driver, color = color)
        axes[3].step(distance, gear, where="post", label = driver, color = color)
        axes[4].plot(distance, RPM, label = driver, color = color)
        return car_data
    else:
        print(f"{driver} has no valid lap recorded")
        return None

def plot_circuit_map(segments, segment_values, cmap, title, colorbar_label, clim = None):
    fig_values, ax_values = plt.subplots(figsize=(8, 8))
    lc = LineCollection(segments, cmap=cmap, linewidths=4)
    lc.set_array(segment_values)
    if clim is not None:
            lc.set_clim(clim[0], clim[1])
    ax_values.add_collection(lc)
    ax_values.autoscale_view()
    fig_values.colorbar(lc, ax=ax_values, label= colorbar_label)
    ax_values.axis("off")
    ax_values.set_aspect("equal")
    ax_values.set_title(title)
    fig_values.tight_layout()
    return fig_values, ax_values

def add_circuit_labels(ax, rotated_corners, corner_numbers, corner_angles, angle, rotated_points, offset=500):
    ax.scatter(rotated_corners[:, 0], rotated_corners[:, 1], color="black", s=20)
    for i, number in enumerate(corner_numbers):
        label_angle = corner_angles[i] + angle
        label_x = np.cos(label_angle) * offset
        label_y = np.sin(label_angle) * offset
        ax.text(rotated_corners[i, 0] + label_x, rotated_corners[i, 1] + label_y, f"T{number}", ha="center", va="center")
    ax.scatter(rotated_points[0, 0], rotated_points[0, 1], color = "black", marker = "s", s = 60, label = "Starting line", zorder = 5)
    ax.legend()
    ax.figure.tight_layout()

    

##Year number check
year = st.selectbox("Select Season", range(2026, 2017, -1))

##GP name check
schedule = fastf1.get_event_schedule(year = year, include_testing = False)
gp_name_list = schedule["EventName"].str.lower().tolist()

gp_name = st.selectbox("Select GP", gp_name_list)

##Session selection
mask_gp_name = schedule["EventName"].str.lower() == gp_name
selected_gp_session = schedule[mask_gp_name]
session_column = selected_gp_session[["Session1", "Session2", "Session3", "Session4", "Session5"]]
session_list = session_column.iloc[0].dropna().tolist()
session_id = st.selectbox("Select Session", session_list)




#Find session from inputs
session = fastf1.get_session(year, gp_name, session_id)
session.load(weather=False)
laps=session.laps

##Check driver name
driver_list = laps["Driver"].unique().tolist()

##Multiple drivers selected
selected_drivers = st.multiselect("Select Drivers", driver_list)
num_of_driver = len(selected_drivers)
if num_of_driver == 0:
    st.info("Please select at least one driver.")
    st.stop()
telemetry_container = st.container()

##Multiple fastest lap
fastest_laps = {}
for driver in selected_drivers:
    fastest_laps[driver] = find_fastest_lap(laps, driver)



#Plotting with common distance
fig, axes = plt.subplots(6, 1, sharex=True, figsize=(12, 12))
colors = plt.get_cmap("tab20", num_of_driver)
driver_color = {}
telemetry_data = {}

#Plotting loop
for i, (driver, fastest_lap) in enumerate(fastest_laps.items()):
    driver_color[driver] = colors(i)
    telemetry_data[driver] = plot_telemetry(fastest_lap, driver, driver_color[driver], axes)


lap_distances = []
for driver in selected_drivers:
    if (telemetry_data[driver] is None) or (telemetry_data[driver].empty):
        print("No car data")
    else:
        lap_distances.append(telemetry_data[driver]["Distance"].max())

##Time delta
if len(lap_distances) > 0:
    min_distance = int(min(lap_distances))
    common_distance = np.arange(0, min_distance+1, 1)
    interpolated_times = {}
    for driver in selected_drivers:
        if (telemetry_data[driver] is None) or (telemetry_data[driver].empty):
            print("No car data")
        else:
            interpolated_times[driver] = np.interp(common_distance, telemetry_data[driver]["Distance"], telemetry_data[driver]["Time"].dt.total_seconds())
    reference_driver = min(interpolated_times.keys(), key = lambda driver: fastest_laps[driver]["LapTime"])

    if len(interpolated_times) >= 2:
        reference_time = interpolated_times[reference_driver]
        time_deltas = {}
        for driver in interpolated_times:
            time_deltas[driver] = interpolated_times[driver] - reference_time
            axes[5].plot(common_distance, time_deltas[driver], label = driver, color = driver_color[driver])
    reference_lap = fastest_laps[reference_driver]
    position_data = reference_lap.get_pos_data()

    ##Circuit map
    ##Circuit info
    circuit_info = session.get_circuit_info()
    angle = np.deg2rad(circuit_info.rotation)
    rotation_matrix = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    points = np.column_stack((position_data["X"], position_data["Y"]))
    rotated_points = points @ rotation_matrix.T


    #Interpolate speed against time
    position_time = position_data["SessionTime"].dt.total_seconds()
    car_time = telemetry_data[reference_driver]["SessionTime"].dt.total_seconds()
    car_speed = telemetry_data[reference_driver]["Speed"]
    interpolated_speed = np.interp(position_time, car_time, car_speed)
    
    segments = np.stack((rotated_points[:-1], rotated_points[1:]), axis=1)
    segment_speed = (interpolated_speed[:-1]+interpolated_speed[1:]) / 2
    #Corners label
    corner_points = np.column_stack((circuit_info.corners["X"], circuit_info.corners["Y"]))
    rotated_corners = corner_points @ rotation_matrix.T
    corner_numbers = circuit_info.corners["Number"].tolist()

    #Corner label off set from track
    corner_angles = np.deg2rad(circuit_info.corners["Angle"])

    #Speed map
    fig_map, ax_map = plot_circuit_map(segments, segment_speed, "turbo", f"{gp_name.title()} - {reference_driver} Speed Map", "Speed (km/h)")
    add_circuit_labels(ax_map, rotated_corners, corner_numbers, corner_angles, angle, rotated_points)
    st.container(horizontal_alignment="center").pyplot(fig_map, width=1000)
    plt.close(fig_map)

    #Throttle map
    car_throttle = telemetry_data[reference_driver]["Throttle"]
    interpolated_throttle = np.interp(position_time, car_time, car_throttle)
    segment_throttle = (interpolated_throttle[:-1] + interpolated_throttle[1:])/2
    fig_throttle, ax_throttle = plot_circuit_map(segments, segment_throttle, "RdYlGn", 
                                                 f"{gp_name.title()} - {reference_driver} Throttle Map", "Throttle (%)", (0, 100))
    add_circuit_labels(ax_throttle, rotated_corners, corner_numbers, corner_angles, angle, rotated_points)
    st.container(horizontal_alignment="center").pyplot(fig_throttle, width=1000)
    plt.close(fig_throttle)


    # Brake map
    car_brake = telemetry_data[reference_driver]["Brake"].astype(int)
    position_time_array = position_time.to_numpy()
    segment_time = (position_time_array[:-1] + position_time_array[1:])/2
    brake_indices = np.searchsorted(car_time, segment_time, side="right") - 1
    brake_indices = np.clip(brake_indices, 0, len(car_brake) - 1)
    segment_brake = car_brake.to_numpy()[brake_indices]
    fig_brake, ax_brake = plot_circuit_map(segments, segment_brake, "RdYlGn_r", f"{gp_name.title()} - {reference_driver} Brake Map", "Brake State", (0, 1))
    add_circuit_labels(ax_brake, rotated_corners, corner_numbers, corner_angles, angle, rotated_points)
    st.container(horizontal_alignment="center").pyplot(fig_brake, width=1000)
    plt.close(fig_brake)

    #Driver comparison
    car_distance = telemetry_data[reference_driver]["Distance"]
    position_distance = np.interp(position_time, car_time, car_distance)
    position_times = {}
    for driver in interpolated_times:
        position_times[driver] = np.interp(position_distance, common_distance, interpolated_times[driver], left=np.nan, right=np.nan)

    segment_times = {}
    for driver in position_times:
        segment_times[driver] = np.diff(position_times[driver])
    comparison_drivers = list(segment_times.keys())
    segment_time_matrix = np.stack(list(segment_times.values()), axis=0)
    clean_segment_times = np.where((np.isfinite(segment_time_matrix)) & (segment_time_matrix > 0), segment_time_matrix, np.inf)
    valid_segment = np.all(np.isfinite(clean_segment_times), axis=0)
    fastest_indices = np.argmin(clean_segment_times, axis=0)
    segment_colors = []
    comparison_colors = []
    for driver in comparison_drivers:
        comparison_colors.append(driver_color[driver])

    for i, index in enumerate(fastest_indices):
        if (valid_segment[i]):
            segment_colors.append(comparison_colors[index])
        else:
            segment_colors.append("grey")

    ##Plotting driver comparison map
    if len(comparison_drivers) >= 2:
        fig_comparison, ax_comparison = plt.subplots(figsize=(8, 8))

        lc_comparison = LineCollection(segments, colors = segment_colors, linewidths = 4)

        ax_comparison.add_collection(lc_comparison)
        ax_comparison.autoscale_view()
        ax_comparison.set_aspect("equal")
        ax_comparison.set_title(f"{gp_name.title()} - Driver Performance Comparison")
        ax_comparison.axis("off")

        add_circuit_labels(ax_comparison, rotated_corners, corner_numbers, corner_angles, angle, rotated_points)
        handles, labels = ax_comparison.get_legend_handles_labels()
        

        for driver in comparison_drivers:
            handles.append(Line2D([0], [0], color=driver_color[driver], linewidth=4, label=driver))

        handles.append(Line2D([0], [0], color="grey", linewidth=4, label="No valid data"))

        ax_comparison.legend(handles=handles)
        fig_comparison.tight_layout()
        st.container(horizontal_alignment="center").pyplot(fig_comparison, width=1000)
        plt.close(fig_comparison)

    ##Sector comparison
    sector_times = {}
    for driver, fastest_lap in fastest_laps.items():
        if fastest_laps[driver] is not None:
            sector_times[driver] = [fastest_lap["Sector1Time"].total_seconds(), fastest_lap["Sector2Time"].total_seconds(), 
                                    fastest_lap["Sector3Time"].total_seconds(), fastest_lap["LapTime"].total_seconds()]
    sector_df = pd.DataFrame.from_dict(sector_times, orient="index", columns=["Sector 1", "Sector 2", "Sector 3", "Lap Time"])

    #Sort driver by lap time
    sector_df = sector_df.sort_values(by="Lap Time")
    fastest_sectors = sector_df.min()
    fastest_sector_drivers = sector_df.idxmin()

    sector_deltas = sector_df - fastest_sectors
    sector_plot_data = sector_deltas[["Sector 1", "Sector 2", "Sector 3"]]
    sector_plot_data = sector_plot_data.T
    fig_sector, ax_sector = plt.subplots(figsize=(10, 5))

    sector_plot_data.plot(kind="bar", ax=ax_sector, color=driver_color, rot=0)
    ax_sector.set_title("Sector Time Comparison")
    ax_sector.set_ylabel("Time loss (s)")
    ax_sector.set_xlabel("Sector")
    ax_sector.grid(True, axis="y", alpha=0.3)
    ax_sector.set_axisbelow(True)
    ax_sector.figure.tight_layout()
    st.container(horizontal_alignment="center").pyplot(ax_sector.figure, width=1000)
    plt.close(ax_sector.figure)

    ##Theoretical fastest lap
    theoretical_laps = {}
    for driver in selected_drivers:
        mask = (laps["Driver"] == driver) & (laps["Deleted"] == False) & (laps["LapTime"].notna())
        valid_laps = laps[mask]
        if valid_laps.empty:
            print("No valid lap")
        else:
            best_s1 = valid_laps["Sector1Time"].min()
            best_s2 = valid_laps["Sector2Time"].min()
            best_s3 = valid_laps["Sector3Time"].min()
            if pd.notna(best_s1) and pd.notna(best_s2) and pd.notna(best_s3):
                theoretical_laps[driver] = (best_s1 + best_s2 + best_s3).total_seconds()
    sector_df["Theoretical Lap"] = pd.Series(theoretical_laps)
    sector_df["Potential"] = sector_df["Lap Time"] - sector_df["Theoretical Lap"]
    st.dataframe(sector_df.round(3))
    fig_potential, ax_potential = plt.subplots(figsize=(8, 5))

    sector_df["Potential"].plot(kind="bar",ax=ax_potential,color=[driver_color[driver] for driver in sector_df.index],rot=0)
    ax_potential.bar_label(ax_potential.containers[0], fmt="%.3f")
    ax_potential.set_title("Theoretical Lap Improvement")
    ax_potential.set_xlabel("Driver")
    ax_potential.set_ylabel("Potential Time Gain (s)")
    ax_potential.grid(True, axis="y", alpha=0.3)
    ax_potential.set_axisbelow(True)
    ax_potential.margins(y=0.15)
    ax_potential.figure.tight_layout()
    st.container(horizontal_alignment="center").pyplot(ax_potential.figure, width=1000)
    plt.close(ax_potential.figure)











if(any(fastest_lap is not None for fastest_lap in fastest_laps.values())):
    ##plotting
    axes[5].set_xlabel("Distance (m)")
    axes[0].set_ylabel("Speed (km/h)")
    axes[1].set_ylabel("Throttle (%)")
    axes[2].set_ylabel("Brake")
    axes[3].set_ylabel("Gear")
    axes[4].set_ylabel("RPM")
    axes[5].set_ylabel("Delta (s)")
    axes[0].set_title("Speed")
    axes[1].set_title("Throttle")
    axes[2].set_title("Brake")
    axes[3].set_title("Gear")
    axes[4].set_title("RPM")
    axes[5].set_title("Delta")
    axes[5].axhline(y=0, color="black", linestyle="--")
    for x in range (6):
        axes[x].grid(True)
        axes[x].legend()
    fig.tight_layout()
    telemetry_container.pyplot(fig)
plt.close(fig)
    

