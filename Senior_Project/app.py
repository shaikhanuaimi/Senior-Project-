# Imports:
import folium #used to create OpenStreetMaps Maps
from streamlit_folium import st_folium #used to display folium map in streamlit
import streamlit as st  # streamlit (st): builds a simple web app UI.
import time  # time: lets the animation pause briefly between frames.
import json  # json: stores usernames, passwords, and hints in a separate file.
import os  # os: checks whether the users file already exists.
from streamlit.components.v1 import html  # html: renders custom HTML/CSS inside Streamlit.
from traffic_model import load_csv_row, run_simulation, summarize  # imports helper functions from the traffic_model file.
from ml_support import train_model, predict_wait  # imports the simple ML support model.
from sklearn.linear_model import LinearRegression  # LinearRegression is used for the comparison graph.
import numpy as np  # numpy helps create numeric arrays for regression.
import matplotlib.pyplot as plt  # matplotlib is used to draw the regression comparison graph.
from PIL import Image, ImageDraw  # Used to open images and draw direction arrows on top of them.
import plotly.graph_objects as go
from streamlit_autorefresh import st_autorefresh
import random
from datetime import datetime

st.set_page_config(layout="wide")

# =============================
# Infrastructure history list
# =============================

def render_infrastructure_history_list(prefix):
    # This shows saved infrastructure tests as clickable history rows.
    # prefix makes button keys unique so Streamlit does not crash.

    st.markdown("### Test History")

    if "infrastructure_history" not in st.session_state:
        st.session_state.infrastructure_history = load_infrastructure_history()

    if "selected_infrastructure_test" not in st.session_state:
        st.session_state.selected_infrastructure_test = None

    if len(st.session_state.infrastructure_history) == 0:
        st.info("No infrastructure tests have been run yet.")
        return

    for index, test in enumerate(st.session_state.infrastructure_history):

        # Green check for good tests, red X for bad tests.
        icon = "✅" if test["recommendation"] != "not_recommended" else "❌"

        # Clickable saved test row.
        if st.button(
            f"{icon}  {test['name']}   |   {test['intersection']} • {test['change_type']}   |   {test['improvement_percent']:.2f}%",
            key=f"{prefix}_history_{index}",
            use_container_width=True
        ):
            # Save selected test so it can show instantly without rerunning.
            st.session_state.selected_infrastructure_test = test
            st.rerun()

# =============================
# Custom login page styling (FIXED COLORS)
# =============================

st.markdown(
    """
    <style>
    /* Fix dropdown selected value (inside the box) */
    div[data-baseweb="select"] span {
        color: black !important;
    }

    /* Fix dropdown menu background */
    ul[role="listbox"] {
        background-color: white !important;
    }

    /* Fix dropdown options text */
    li[role="option"] {
        color: black !important;
        background-color: white !important;
    }

    /* Fix hovered option */
    li[role="option"]:hover {
        background-color: #e6f0ff !important;
        color: black !important;
    }
    </style>
    """,
    unsafe_allow_html=True
)

# =============================
# Login system settings
# =============================

USER_FILE = "users.json"
MAX_TRIES = 3

# USER_FILE:
# This is the separate file where usernames, passwords, and hints are stored.

# MAX_TRIES:
# This controls how many login attempts the user gets before reset is required.

INFRA_HISTORY_FILE = "infrastructure_history.json"


# =============================
# User file setup
# =============================

def load_users():
    # This function loads users from the users.json file.

    if not os.path.exists(USER_FILE):
        # If users.json does not exist yet, create it with the default admin account.

        default_users = {
            "admin": {
                "password": "1234",
                "hint": "Default admin password"
            }
        }

        with open(USER_FILE, "w") as file:
            json.dump(default_users, file, indent=4)

        # This creates the first saved user file.

    with open(USER_FILE, "r") as file:
        return json.load(file)

    # This returns all saved users as a Python dictionary.


def save_users(users):
    # This function saves updated user information into users.json.

    with open(USER_FILE, "w") as file:
        json.dump(users, file, indent=4)

    # Every time a new user is created or a password is reset,
    # this file is updated automatically.

# =============================
# Infrastructure history file setup
# =============================

def load_infrastructure_history():
    # Loads saved infrastructure history from JSON file (persists after refresh)

    if not os.path.exists(INFRA_HISTORY_FILE):
        return []

    with open(INFRA_HISTORY_FILE, "r") as file:
        return json.load(file)


def save_infrastructure_history(history):
    # Saves infrastructure history permanently

    with open(INFRA_HISTORY_FILE, "w") as file:
        json.dump(history, file, indent=4)

users = load_users()

# Loads the saved users when the app starts.

# =============================
# Password rule checker
# =============================

def is_valid_password(password):
    # This function checks if the password follows the required rules.

    has_8_characters = len(password) >= 8
    has_number = any(char.isdigit() for char in password)
    has_special_symbol = any(not char.isalnum() for char in password)

    # has_8_characters:
    # Password must be at least 8 characters long.

    # has_number:
    # Password must include at least 1 number.

    # has_special_symbol:
    # Password must include at least 1 special symbol like @, #, !, or ?.

    return has_8_characters and has_number and has_special_symbol


# =============================
# Session state setup
# =============================

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

# logged_in:
# This stores whether the user successfully logged in.


if "login_tries" not in st.session_state:
    st.session_state.login_tries = MAX_TRIES

# login_tries:
# This stores how many login attempts are left.


if "login_mode" not in st.session_state:
    st.session_state.login_mode = "Existing User"

# login_mode:
# This stores whether the user selected Existing User or New User.


if "reset_mode" not in st.session_state:
    st.session_state.reset_mode = None

# reset_mode:
# This stores whether the user selected Forgot Password or Reset Password.

if "force_password_change" not in st.session_state:
    st.session_state.force_password_change = False

# force_password_change:
# This stores whether the user must change their password before entering the app.

# False:
# Means the user can continue normally.

# True:
# Means the user must go to the change password page first.


# =============================
# Existing user login page
# =============================

def existing_user_page():

    # These lines display the styled title and subtitle for the login page.

    st.info("Please enter your username and password.")

    # Blue message:
    # Gives the user simple instructions before logging in.

    username = st.text_input("Username", key="login_username")
    password = st.text_input("Password", type="password", key="login_password")

    # Username:
    # The user types their existing username.

    # Password:
    # The password field is hidden using type="password".

    if st.session_state.login_tries <= 0:
        st.error("Please reset your username or password.")

        # Red message:
        # Appears when the user has used all login attempts.

        if st.button("Reset Password", key="locked_reset_button"):
            st.session_state.reset_mode = "Reset Password"
            st.rerun()

        # Reset Password button:
        # Appears when the user has no tries left.

        return

    if st.button("Login", key="login_button"):
        # When the Login button is clicked, the app checks the saved users file.

        if username in users and password == users[username]["password"]:
            st.session_state.current_user = username
            st.session_state.login_tries = MAX_TRIES

            # current_user:
            # Stores which user successfully logged in.

            # login_tries:
            # Resets attempts after correct login.

            if users[username].get("require_password_change", False):
                st.session_state.force_password_change = True
                st.rerun()

                # If admin created the user:
                # The user must change their password first.

            else:
                st.session_state.logged_in = True
                st.rerun()

                # If password change is not required:
                # The user enters the main app normally.

            # st.rerun():
            # refreshes the page so the login screen disappears immediately.

            st.success("Login successful.")
            st.rerun()

            # Green message:
            # Shows that the login worked.

        else:
            st.session_state.login_tries -= 1

            # If login fails:
            # One attempt is removed.

            if username in users:
                st.warning(f"Password hint: {users[username]['hint']}")

                # Yellow message:
                # If the username exists, the password hint appears.

            if st.session_state.login_tries == 1:
                st.warning("Last attempt remaining.")

                # Yellow message:
                # Warns the user when only one attempt is left.

            if st.session_state.login_tries > 0:
                st.error(
                    f"Incorrect username or password, {st.session_state.login_tries} tries left."
                )

                # Red message:
                # Shows incorrect login and remaining attempts.

            else:
                st.error("Please reset your username or password.")

                # Red message:
                # Shows when no tries are left.

    if st.button("Forgot Password", key="forgot_password_button"):
        st.session_state.reset_mode = "Forgot Password"
        st.rerun()

    # Forgot Password:
    # Lets the user reset their password before all attempts are used.


# =============================
# New user page
# =============================

def new_user_page():
    # This function displays the new user registration page.

    st.markdown('<div class="login-title">Create Account</div>', unsafe_allow_html=True)
    st.markdown('<div class="login-subtitle">Register a new user account</div>', unsafe_allow_html=True)

    # These lines display the styled title and subtitle for creating an account.

    st.info("Create a username, password, and password hint.")

    # Blue message:
    # Tells the user what information is needed.

    new_username = st.text_input("Create Username", key="new_username")
    new_password = st.text_input("Create Password", type="password", key="new_password")
    hint = st.text_input("Hint", key="new_hint")

    # Create Username:
    # The new user chooses a username.

    # Create Password:
    # The new user chooses a password.

    # Hint:
    # The user creates a hint that appears after failed login attempts.

    if st.button("Create User", key="create_user_button"):
        if new_username == "" or new_password == "" or hint == "":
            st.error("Please fill in username, password, and hint.")

            # Red message:
            # Prevents empty user accounts.

        elif new_username in users:
            st.error("This username already exists. Please choose another one.")

            # Red message:
            # Prevents duplicate usernames.

        else:
            users[new_username] = {
                "password": new_password,
                "hint": hint
            }

            save_users(users)

            # Saves the new user into users.json.

            st.session_state.login_message = "User created successfully. You can now log in."
            st.session_state.login_mode = "Existing User"
            st.rerun()

            # The success message is stored because Streamlit reruns immediately.
            # It will be displayed on the login page after reload.


# =============================
# Password reset page
# =============================

def password_reset_page(title):
    # This page handles both:
    # Forgot Password and Reset Password

    st.markdown(f'<div class="login-title">{title}</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="login-subtitle">Enter your username and new password</div>',
        unsafe_allow_html=True
    )

    st.info("Enter your username and choose a new password.")

    # -----------------------------
    # Inputs
    # -----------------------------
    reset_username = st.text_input("Username", key="reset_username").strip()

    new_password = st.text_input(
        "New Password",
        type="password",
        key="reset_new_password"
    )

    # -----------------------------
    # Reset button
    # -----------------------------
    if st.button("Reset Password", key="reset_password_button"):

        # Username must exist
        if reset_username == "":
            st.error("Username is required.")

        elif reset_username not in users:
            st.error("Username not found.")

        # Password validation
        elif new_password == "":
            st.error("New password is required.")

        elif new_password == users[reset_username]["password"]:
            st.error("New password cannot be the same as the previous password.")

        elif not is_valid_password(new_password):
            st.error("Password must be at least 8 characters and include 1 number and 1 special symbol.")

        else:
            # Update password
            users[reset_username]["password"] = new_password

            # Remove forced change
            users[reset_username]["require_password_change"] = False

            # Save to file
            save_users(users)

            # Reset login attempts
            st.session_state.login_tries = MAX_TRIES

            # Exit reset mode
            st.session_state.reset_mode = None

            # Show success message on login page
            st.session_state.login_message = f"{title} successful. Please log in again."

            st.rerun()

    # -----------------------------
    # Back button (ONLY ONCE)
    # -----------------------------
    if st.button("Back to Login", key="back_to_login_button_reset"):
        st.session_state.reset_mode = None
        st.rerun()


# =============================
# First login password change page
# =============================

def force_password_change_page():
    # This page appears when a new user logs in for the first time.
    # The user must enter their old password and create a new password.

    st.markdown('<div class="login-title">Change Password</div>', unsafe_allow_html=True)
    st.markdown('<div class="login-subtitle">You must change your temporary password before continuing</div>', unsafe_allow_html=True)

    old_password = st.text_input("Old Password *", type="password", key="force_old_password")
    new_password = st.text_input("New Password *", type="password", key="force_new_password")
    hint = st.text_input("Hint (optional)", key="force_hint")

    # Old Password *:
    # Mandatory field.
    # User must type the password given by admin.

    # New Password *:
    # Mandatory field.
    # Must follow password rules.

    # Hint:
    # Optional field.
    # User can leave it blank.

    if st.button("Update Password", key="force_update_password"):

        users = load_users()
        username = st.session_state.current_user

        if old_password == "" or new_password == "":
            st.error("Old password and new password are required.")

        elif old_password != users[username]["password"]:
            st.error("Old password is incorrect.")

        elif new_password == old_password:
            st.error("New password cannot be the same as the old password.")

        elif not is_valid_password(new_password):
            st.error("New password must be at least 8 characters and include 1 number and 1 special symbol.")

        else:
            users[username]["password"] = new_password
            users[username]["require_password_change"] = False

            if hint != "":
                users[username]["hint"] = hint

            save_users(users)

            st.session_state.force_password_change = False
            st.session_state.logged_in = True
            st.session_state.login_message = "Password changed successfully."
            st.rerun()

            # After successful password change:
            # password is updated
            # forced change is removed
            # user enters the main system

# =============================
# Login page controller
# =============================

def login_page():
    # This function controls the login screen only.
    # It should only appear when the user is NOT logged in.

    left_col, center_col, right_col = st.columns([0.3, 3.2, 0.3])

    # These columns control the width of the login page.
    # 0.3 on the left and right creates small side margins.
    # 3.2 in the middle makes the login area wide like a webpage.

    with center_col:

        # =============================
        # Login page title
        # =============================

        st.markdown('<div class="login-title">Traffic Decision Support</div>', unsafe_allow_html=True)
        st.markdown('<div class="login-subtitle">Login to continue to the dashboard</div>', unsafe_allow_html=True)

        # These two lines show the page title and subtitle.
        # They should appear only once on the login page.

        # =============================
        # Message display
        # =============================

        if "login_message" in st.session_state:
            st.success(st.session_state.login_message)
            del st.session_state.login_message

        # Shows saved messages from:
        # password reset
        # forgot password
        # admin-created user messages

        # =============================
        # Reset mode check
        # =============================

        if st.session_state.reset_mode is not None:
            password_reset_page(st.session_state.reset_mode)
            return

        # If the user clicked Forgot Password or Reset Password:
        # show the reset page instead of the login form.

        if st.session_state.force_password_change:
            force_password_change_page()
            return

        # =============================
        # Login form
        # =============================

        existing_user_page()

        # This shows the username/password login form.
        # No bordered container is used here.
        # This prevents the small app-card layout.
# =============================
# Login gate
# =============================

if not st.session_state.logged_in:
    login_page()
    st.stop()

# If the user is not logged in:
# Show the login system
# Stop the rest of the app from running
# This protects the traffic decision-support system.

# =============================
# Sidebar user welcome + profile
# =============================

current_user = st.session_state.get("current_user", "User")
# current_user:
# Gets the username of the logged-in user.
# If no username is found, it shows "User" as a backup.

display_name = current_user.replace("_", " ").title()
# display_name:
# Makes the username look nicer in the sidebar.
# Example:
# "admin" becomes "Admin"
# "user_2" becomes "User 2"

st.sidebar.markdown(f"### Welcome, {display_name}")
# Shows a welcome message in the sidebar.

profile_clicked = st.sidebar.button("👤 Profile", key="profile_button")
# Profile button:
# Shows the user's profile page when clicked.
# 👤 is the profile icon before the word Profile.

if "show_profile" not in st.session_state:
    st.session_state.show_profile = False
# show_profile:
# Tracks whether the user clicked the Profile button.

if profile_clicked:
    st.session_state.show_profile = True
# If Profile is clicked:
# The profile page becomes active.

# =============================
# Profile page
# =============================

if st.session_state.show_profile:

    st.title("User Profile")

    users = load_users()
    username = st.session_state.get("current_user")

    # current_user:
    # Gets the username of the logged-in user.

    if username in users:

        st.markdown(
            f"""
            <div style="text-align:center; margin-top:30px;">
                <div style="font-size:110px;">👤</div>
                <h2>{username}</h2>
            </div>
            """,
            unsafe_allow_html=True
        )

        # This creates a large profile icon in the center.
        # The username appears underneath it.

        st.write("### Account Information")

        st.write(f"Username: {username}")
        # Shows the logged-in username.

        show_password = st.toggle("Show Password", key="show_own_password")
        # Toggle:
        # Works like an eye icon.
        # If ON, password becomes visible.
        # If OFF, password stays hidden.

        if show_password:
            st.write(f"Password: {users[username]['password']}")
        else:
            st.write("Password: ********")

        # This only shows the password for the currently logged-in user.

        # =============================
        # Change password from profile
        # =============================

        if "profile_change_password" not in st.session_state:
            st.session_state.profile_change_password = False

        # profile_change_password:
        # Stores whether the user clicked Change Password inside the profile page.

        if st.button("Change Password", key="profile_change_password_button"):
            st.session_state.profile_change_password = True

        # Change Password button:
        # Opens the password change form under the profile information.

        if st.session_state.profile_change_password:

            old_password = st.text_input("Old Password *", type="password", key="profile_old_password")
            new_password = st.text_input("New Password *", type="password", key="profile_new_password")
            hint = st.text_input("Hint (optional)", key="profile_hint")

            # Old Password *:
            # Mandatory field.
            # User must type their current password.

            # New Password *:
            # Mandatory field.
            # Must follow password rules.

            # Hint:
            # Optional field.
            # User can leave it empty.

            if st.button("Update Password", key="profile_update_password"):

                if old_password == "" or new_password == "":
                    st.error("Old password and new password are required.")

                elif old_password != users[username]["password"]:
                    st.error("Old password is incorrect.")

                elif new_password == old_password:
                    st.error("New password cannot be the same as the old password.")

                elif not is_valid_password(new_password):
                    st.error("New password must be at least 8 characters and include 1 number and 1 special symbol.")

                else:
                    users[username]["password"] = new_password

                    if hint != "":
                        users[username]["hint"] = hint

                    save_users(users)

                    st.success("Password updated successfully.")
                    st.session_state.profile_change_password = False

                    # Password is updated in users.json.
                    # If hint is filled in, the hint is updated too.
                    # If hint is blank, the old hint stays the same.

    else:
        st.error("User profile not found.")

        # This only appears if current_user is missing
        # or if the username does not exist in users.json.

    if st.button("Back to Dashboard", key="back_from_profile"):
        st.session_state.show_profile = False
        st.rerun()

    st.stop()

# st.stop():
# Stops the normal dashboard/simulation pages from showing under the profile page.

# =============================
# Admin panel (only for admin user)
# =============================

admin_page = None

# admin_page:
# This stores what the admin selected from the sidebar.
# It starts as None so normal users do not see admin pages.

if st.session_state.logged_in and st.session_state.get("current_user") == "admin":

    st.sidebar.markdown("### Admin Panel")

    admin_page = st.sidebar.selectbox(
        "Admin Options",
        [
            "None",
            "View Users",
            "Create User"
        ],
        key="admin_option"
    )

    # Admin Options:
    # None → shows the normal traffic app pages.
    # View Users → shows only the list of existing users.
    # Create User → shows only the create user form.

# =============================
# User hint page
# =============================

account_option = st.sidebar.selectbox(
    "Account Options",
    ["None", "Add / Update Hint"],
    key="account_option"
)

# Account Options:
# Lets users manage their own account settings.

if account_option == "Add / Update Hint":

    st.title("Add / Update Password Hint")

    new_hint = st.text_input("New Hint", key="user_new_hint")

    if st.button("Save Hint", key="save_user_hint"):

        users = load_users()
        username = st.session_state.current_user

        users[username]["hint"] = new_hint
        save_users(users)

        st.success("Hint updated successfully.")

    st.stop()

# This page lets users add or update their own hint later.
# The hint is optional and controlled by the user.


# =============================
# Admin pages
# =============================

if admin_page == "View Users":

    st.title("User Management")
    st.write("### Existing Users (passwords hidden)")

    users = load_users()

    for user in users:
        st.write(f"- {user}")

    st.stop()

    # st.stop():
    # This stops the normal Dashboard / Simulation / Infrastructure pages from showing underneath.
    # This makes View Users behave like its own page.


elif admin_page == "Create User":

    st.title("Create New User")

    new_username = st.text_input("New Username", key="admin_new_user")
    new_password = st.text_input("New Password", type="password", key="admin_new_pass")

    # New Username:
    # Admin creates the username for the new user.

    # New Password:
    # Admin creates the temporary password.
    # The user will be forced to change it after first login.

    if st.button("Create User", key="admin_create_btn"):

        if new_username == "" or new_password == "":
            st.error("Username and password are required.")

        elif new_username in users:
            st.error("Username already exists.")

        elif not is_valid_password(new_password):
            st.error("Password must be at least 8 characters and include 1 number and 1 special symbol.")

        else:
            users[new_username] = {
                "password": new_password,
                "hint": "",
                "require_password_change": True
            }

            save_users(users)

            st.success("User created successfully. The user must change their password after first login.")

    # require_password_change:
    # This is set to True for new users created by admin.
    # It forces the user to change their password before entering the main system.

    # hint:
    # Hint starts empty because admin no longer creates hints for users.
    # The user can add their own hint later.

    st.stop()

    # st.stop():
    # This stops the normal traffic pages from appearing underneath the admin form.

# =============================
# Main app settings
# =============================

CSV_FILE = "fake_traffic2.csv"
# This is the CSV file used by the app.


# =============================
# Sidebar navigation
# =============================

st.sidebar.title("Traffic Menu")
# This adds a title to the sidebar.

page = st.sidebar.radio(
    "Go to",
    [
        "Dashboard",
        "Simulation",
        "Infrastructure",
        "Analytics",
        "Scenarios"
    ]
)
# This creates the sidebar pages:
# Dashboard
# Simulation
# Infrastructure
# Analytics
# Scenarios

# =============================
# Logout button at bottom
# =============================

st.sidebar.markdown("<br><br><br><br><br><br>", unsafe_allow_html=True)
# Adds space so the logout button appears lower in the sidebar.

logout_col1, logout_col2 = st.sidebar.columns([2, 1])
# Creates two sidebar columns.
# The second column places the logout button more toward the right.

with logout_col2:
    if st.button("Logout", key="logout_button"):
        st.session_state.logged_in = False
        st.session_state.login_tries = MAX_TRIES
        st.session_state.reset_mode = None
        st.session_state.force_password_change = False
        st.session_state.show_profile = False
        st.rerun()

# Logout:
# Logs the user out.
# Resets login tries.
# Clears reset/password-change/profile pages.
# Reloads the app back to the login page.

# =============================
# ML model setup
# =============================

@st.cache_resource
def get_ml_model():
    # This trains the ML model once and keeps it saved while the app is running.
    return train_model(CSV_FILE)


ml_model = get_ml_model()
# This loads the ML model so it can be used for simple prediction support.


# =============================
# Shared input functions
# =============================

def get_intersection_input(key_name):
    # This dropdown lets the user choose the intersection/location.
    return st.selectbox(
        "Intersection",
        [
            "School_Zone",
            "City_Center",
            "Residential_Area",
            "Highway_Exit"
        ],
        key=key_name
    )


def get_time_block_input(key_name):
    # This is your original 24-hour time list.
    # I did not change the time blocks.
    return st.selectbox(
        "Time Block",
        [
            "00:00-01:00","01:00-02:00","02:00-03:00","03:00-04:00",
            "04:00-05:00","05:00-06:00","06:00-07:00","07:00-08:00",
            "08:00-09:00","09:00-10:00","10:00-11:00","11:00-12:00",
            "12:00-13:00","13:00-14:00","14:00-15:00","15:00-16:00",
            "16:00-17:00","17:00-18:00","18:00-19:00","19:00-20:00",
            "20:00-21:00","21:00-22:00","22:00-23:00","23:00-00:00"
        ],
        key=key_name
    )


def get_traffic_condition_input(key_name):
    # This dropdown contains the final scenario options for the project.
    return st.selectbox(
        "Scenario",
        [
            "normal",
            "peak_morning",
            "peak_evening",
            "rain",
            "sandstorm",
            "accident",
            "event",
            "construction"
        ],
        key=key_name
    )

# Scenario:
# normal → regular traffic
# peak_morning → morning rush hour
# peak_evening → evening rush hour
# rain → rainy weather condition
# sandstorm → severe weather condition
# accident → accident/diversion case
# event → event-based traffic increase
# construction → roadwork delay


def get_json_scenario_input(key_name):
    # This dropdown follows the scenario list from the JSON InfrastructureTest entity.
    return st.selectbox(
        "Scenario",
        [
            "normal",
            "peak_morning",
            "peak_evening",
            "school_peak",
            "rain",
            "sandstorm",
            "accident",
            "event",
            "construction"
        ],
        key=key_name
    )


def get_infrastructure_change_input(key_name):
    # This dropdown contains the final infrastructure decision options.
    return st.selectbox(
        "Infrastructure Decision",
        [
            "add_lane",
            "remove_lane",
            "add_bridge",
            "add_underpass",
            "add_roundabout",
            "add_u_turn",
            "add_pedestrian_bridge",
            "widen_road"
        ],
        key=key_name
    )

# Infrastructure Decision:
# add_lane → adds capacity
# remove_lane → reduces capacity
# add_bridge → improves traffic flow
# add_underpass → reduces intersection conflict
# add_roundabout → balances movement
# add_u_turn → improves turning flow
# add_pedestrian_bridge → reduces pedestrian interruption
# widen_road → improves both directions


def get_direction_input(key_name):
    # This dropdown follows the direction list from the JSON InfrastructureTest entity.
    return st.selectbox(
        "Direction",
        [
            "north",
            "south",
            "east",
            "west",
            "all"
        ],
        key=key_name
    )



# =============================
# Direction-based infrastructure change
# =============================

def apply_infrastructure_change(arrival_ns, arrival_ew, change_type, direction, scenario):
    # This function applies infrastructure and scenario effects using separate directions.
    # Instead of treating NS and EW as only two large groups,
    # it splits them into:
    # north
    # south
    # east
    # west

    north = arrival_ns / 2
    south = arrival_ns / 2
    east = arrival_ew / 2
    west = arrival_ew / 2

    # arrival_ns:
    # Represents total North-South traffic.
    # It is split into north and south.

    # arrival_ew:
    # Represents total East-West traffic.
    # It is split into east and west.

    # This makes the infrastructure decision more specific.
    # Example:
    # add_lane + north affects only north traffic.


    # =============================
    # Infrastructure effects
    # =============================

    if change_type == "add_lane":
        # add_lane:
        # Improves capacity in the selected direction.

        if direction == "north":
            north *= 0.80
        elif direction == "south":
            south *= 0.80
        elif direction == "east":
            east *= 0.80
        elif direction == "west":
            west *= 0.80
        elif direction == "all":
            north *= 0.90
            south *= 0.90
            east *= 0.90
            west *= 0.90

    elif change_type == "remove_lane":
        # remove_lane:
        # Reduces road capacity and increases congestion in the selected direction.

        if direction == "north":
            north *= 1.25
        elif direction == "south":
            south *= 1.25
        elif direction == "east":
            east *= 1.25
        elif direction == "west":
            west *= 1.25
        elif direction == "all":
            north *= 1.15
            south *= 1.15
            east *= 1.15
            west *= 1.15

    elif change_type == "add_bridge":
        # add_bridge:
        # Improves flow across the main road connection.
        # It gives stronger improvement to NS and moderate improvement to EW.

        north *= 0.85
        south *= 0.85
        east *= 0.90
        west *= 0.90

    elif change_type == "add_underpass":
        # add_underpass:
        # Reduces conflict at the intersection.
        # It mainly improves NS traffic in this simplified prototype.

        north *= 0.82
        south *= 0.82
        east *= 0.88
        west *= 0.88

    elif change_type == "add_roundabout":
        # add_roundabout:
        # Gives a balanced improvement to all directions.

        north *= 0.92
        south *= 0.92
        east *= 0.92
        west *= 0.92

    elif change_type == "add_u_turn":
        # add_u_turn:
        # Gives a small improvement to turning movement.
        # In this prototype, it slightly improves all directions.

        north *= 0.95
        south *= 0.95
        east *= 0.95
        west *= 0.95

    elif change_type == "add_pedestrian_bridge":
        # add_pedestrian_bridge:
        # Slightly improves vehicle flow by reducing pedestrian crossing interruption.

        north *= 0.97
        south *= 0.97
        east *= 0.97
        west *= 0.97

    elif change_type == "widen_road":
        # widen_road:
        # Improves capacity in all directions.

        north *= 0.88
        south *= 0.88
        east *= 0.88
        west *= 0.88


    # =============================
    # Scenario effects
    # =============================

    if scenario == "normal":
        # normal:
        # No extra change is applied.
        pass

    elif scenario == "peak_morning":
        # peak_morning:
        # Morning traffic is stronger in the North-South direction.

        north *= 1.15
        south *= 1.10
        east *= 1.05
        west *= 1.05

    elif scenario == "peak_evening":
        # peak_evening:
        # Evening traffic is stronger in the East-West direction.

        north *= 1.05
        south *= 1.05
        east *= 1.15
        west *= 1.10

    elif scenario == "rain":
        # rain:
        # Rain slows all directions slightly.

        north *= 1.08
        south *= 1.08
        east *= 1.08
        west *= 1.08

    elif scenario == "sandstorm":
        # sandstorm:
        # Sandstorm has stronger impact than rain because visibility is reduced.

        north *= 1.15
        south *= 1.15
        east *= 1.15
        west *= 1.15

    elif scenario == "accident":
        # accident:
        # Accident increases congestion in all directions.

        north *= 1.20
        south *= 1.20
        east *= 1.20
        west *= 1.20

    elif scenario == "event":
        # event:
        # Event traffic increases demand around the area.

        north *= 1.10
        south *= 1.10
        east *= 1.10
        west *= 1.10

    elif scenario == "construction":
        # construction:
        # Construction reduces road efficiency and increases delay.

        north *= 1.18
        south *= 1.18
        east *= 1.18
        west *= 1.18


    # =============================
    # Merge directions back to SimPy inputs
    # =============================

    new_ns = north + south
    new_ew = east + west

    # The SimPy traffic model currently accepts:
    # NS arrival rate
    # EW arrival rate

    # So after applying direction-based changes,
    # we combine:
    # north + south → new_ns
    # east + west → new_ew

    return new_ns, new_ew

# =============================
# Four-direction infrastructure change
# =============================

def apply_infrastructure_planner_change(north, south, east, west, change_type, direction, scenario):
    # This version is used by app.py because the simulation now uses
    # four separate directions instead of old NS/EW grouped values.

    north = float(north)
    south = float(south)
    east = float(east)
    west = float(west)

    def apply_to_selected(multiplier):
        nonlocal north, south, east, west
        if direction == "north":
            north *= multiplier
        elif direction == "south":
            south *= multiplier
        elif direction == "east":
            east *= multiplier
        elif direction == "west":
            west *= multiplier
        elif direction == "all":
            north *= multiplier
            south *= multiplier
            east *= multiplier
            west *= multiplier

    if change_type == "add_lane":
        apply_to_selected(0.80 if direction != "all" else 0.90)
    elif change_type == "remove_lane":
        apply_to_selected(1.25 if direction != "all" else 1.15)
    elif change_type == "add_bridge":
        north *= 0.85
        south *= 0.85
        east *= 0.90
        west *= 0.90
    elif change_type == "add_underpass":
        north *= 0.82
        south *= 0.82
        east *= 0.88
        west *= 0.88
    elif change_type == "add_roundabout":
        north *= 0.92
        south *= 0.92
        east *= 0.92
        west *= 0.92
    elif change_type == "add_u_turn":
        north *= 0.95
        south *= 0.95
        east *= 0.95
        west *= 0.95
    elif change_type == "add_pedestrian_bridge":
        north *= 0.97
        south *= 0.97
        east *= 0.97
        west *= 0.97
    elif change_type == "widen_road":
        north *= 0.88
        south *= 0.88
        east *= 0.88
        west *= 0.88

    if scenario == "peak_morning":
        north *= 1.15
        south *= 1.10
        east *= 1.05
        west *= 1.05
    elif scenario == "peak_evening":
        north *= 1.05
        south *= 1.05
        east *= 1.15
        west *= 1.10
    elif scenario == "rain":
        north *= 1.08
        south *= 1.08
        east *= 1.08
        west *= 1.08
    elif scenario == "sandstorm":
        north *= 1.15
        south *= 1.15
        east *= 1.15
        west *= 1.15
    elif scenario == "accident":
        north *= 1.20
        south *= 1.20
        east *= 1.20
        west *= 1.20
    elif scenario == "event":
        north *= 1.10
        south *= 1.10
        east *= 1.10
        west *= 1.10
    elif scenario == "construction":
        north *= 1.18
        south *= 1.18
        east *= 1.18
        west *= 1.18

    return north, south, east, west


# =============================
# Scenario analysis
# =============================

def run_scenario_analysis(north, south, east, west, scenario, direction, adaptive):
    # This tests all infrastructure options using SimPy.
    # It now uses four separate directions:
    # north
    # south
    # east
    # west

    changes = [
        "add_lane",
        "remove_lane",
        "add_bridge",
        "add_underpass",
        "add_roundabout",
        "add_u_turn",
        "add_pedestrian_bridge",
        "widen_road"
    ]

    # This list stores the results.
    results = []

    # Test each infrastructure change.
    for change in changes:

        test_north, test_south, test_east, test_west = apply_infrastructure_planner_change(
            north,
            south,
            east,
            west,
            change,
            direction,
            scenario
        )

        # Run SimPy after applying the infrastructure change.
        stats = run_simulation(
            test_north,
            test_south,
            test_east,
            test_west,
            adaptive=adaptive
        )

        # Summarize the SimPy result.
        summary = summarize(stats)

        # Calculate total average wait across all four directions.
        total_avg_wait = (
            summary["avg_wait_north"] +
            summary["avg_wait_south"] +
            summary["avg_wait_east"] +
            summary["avg_wait_west"]
        ) / 4

        # Save the result.
        results.append({
            "change_type": change,
            "avg_wait_north": summary["avg_wait_north"],
            "avg_wait_south": summary["avg_wait_south"],
            "avg_wait_east": summary["avg_wait_east"],
            "avg_wait_west": summary["avg_wait_west"],
            "total_avg_wait": total_avg_wait,
            "total_served": summary["total_served"],
            "total_arrived": summary["total_arrived"]
        })

    # Return all infrastructure comparison results.
    return results


# =============================
# Regression comparison graph
# =============================

def plot_linear_regression_comparison(north, south, east, west, scenario, change_type, direction, adaptive):
    # This creates a before/after regression graph.
    # It now uses four separate directions:
    # north
    # south
    # east
    # west

    x_values = []
    y_before = []
    y_after = []

    # These multipliers test low, normal, and high traffic.
    multipliers = [0.6, 0.8, 1.0, 1.2, 1.4]

    # Run several simulations with different traffic levels.
    for multiplier in multipliers:

        test_north = north * multiplier
        test_south = south * multiplier
        test_east = east * multiplier
        test_west = west * multiplier

        # These values increase or decrease all four directions together.

        before_stats = run_simulation(
            test_north,
            test_south,
            test_east,
            test_west,
            adaptive=adaptive
        )

        # Run simulation before applying infrastructure change.

        before_summary = summarize(before_stats)

        before_wait = (
            before_summary["avg_wait_north"] +
            before_summary["avg_wait_south"] +
            before_summary["avg_wait_east"] +
            before_summary["avg_wait_west"]
        ) / 4

        # Calculates average waiting time across all four directions before the change.

        new_north, new_south, new_east, new_west = apply_infrastructure_planner_change(
            test_north,
            test_south,
            test_east,
            test_west,
            change_type,
            direction,
            scenario
        )

        # Apply selected infrastructure change to the four direction values.

        after_stats = run_simulation(
            new_north,
            new_south,
            new_east,
            new_west,
            adaptive=adaptive
        )

        # Run simulation after applying infrastructure change.

        after_summary = summarize(after_stats)

        after_wait = (
            after_summary["avg_wait_north"] +
            after_summary["avg_wait_south"] +
            after_summary["avg_wait_east"] +
            after_summary["avg_wait_west"]
        ) / 4

        # Calculates average waiting time across all four directions after the change.

        total_arrival = test_north + test_south + test_east + test_west

        # Total arrival rate is used on the x-axis.

        x_values.append(total_arrival)
        y_before.append(before_wait)
        y_after.append(after_wait)

        # Save values for the graph.

    X = np.array(x_values).reshape(-1, 1)
    y_before = np.array(y_before)
    y_after = np.array(y_after)

    # Convert lists into arrays so Linear Regression can use them.

    model_before = LinearRegression()
    model_after = LinearRegression()

    # Create two regression models:
    # one before infrastructure change
    # one after infrastructure change

    model_before.fit(X, y_before)
    model_after.fit(X, y_after)

    # Train both regression models.

    x_line = np.linspace(min(x_values), max(x_values), 100).reshape(-1, 1)

    # Create smooth x-axis values for the regression lines.

    before_line = model_before.predict(x_line)
    after_line = model_after.predict(x_line)

    # Predict the before and after regression lines.

    fig, ax = plt.subplots(figsize=(8, 5))

    # Create the graph figure.

    ax.scatter(x_values, y_before, color="blue", label="Before change")
    ax.scatter(x_values, y_after, color="red", label="After change")

    # Draw the actual simulation points.

    ax.plot(x_line, before_line, color="blue")
    ax.plot(x_line, after_line, color="red")

    # Draw the regression trend lines.

    ax.set_title("Linear Regression Comparison")
    ax.set_xlabel("Total Arrival Rate North + South + East + West")
    ax.set_ylabel("Average Waiting Time min")
    ax.legend()
    ax.grid(True)

    # Add graph labels, legend, and grid.

    return fig

    # Return the completed graph so Streamlit can display it.


# =============================
# Map preview
# =============================

# =============================
# Real OpenStreetMap Map
# =============================

def render_real_osm_map(intersection):
    # These are real latitude/longitude coordinates.
    intersection_coords = {
        "City_Center": [24.45395, 54.35237],
        "School_Zone": [24.429798, 54.430942],
        "Highway_Exit": [24.39823, 54.50526],
        "Residential_Area": [24.44570278, 54.41436111]
    }

    # Get the coordinates for the selected intersection.
    # If the intersection is not found, default to Abu Dhabi city center.
    coords = intersection_coords.get(intersection, [24.4539, 54.3773])

    # Create a real OpenStreetMap map.
    osm_map = folium.Map(
        location=coords,
        zoom_start=15,
        tiles="OpenStreetMap"
    )

    # Add marker for selected intersection.
    folium.Marker(
        location=coords,
        popup=intersection,
        tooltip="Selected Intersection"
    ).add_to(osm_map)

    # Add a circle around the tested area.
    folium.Circle(
        location=coords,
        radius=250,
        popup="Simulation Area",
        fill=True
    ).add_to(osm_map)

    # Show the map in Streamlit.
    st_folium(osm_map, use_container_width=True, height=550)

# =============================
# Animated intersection renderer
# =============================

def render_intersection_html(frame, traffic_condition, infrastructure_change, time_block, intersection, direction="all"):
    phase = frame.get("phase", "YELLOW")

    q_north = int(frame.get("q_north", 0))
    q_south = int(frame.get("q_south", 0))
    q_east = int(frame.get("q_east", 0))
    q_west = int(frame.get("q_west", 0))

    q_north_display = min(q_north, 8)
    q_south_display = min(q_south, 8)
    q_east_display = min(q_east, 8)
    q_west_display = min(q_west, 8)

    hour = int(time_block.split(":")[0])

    if 6 <= hour < 18:
        sky_background = "linear-gradient(#87CEEB, #dff6ff)"
        text_color = "#111"
        time_label = "Day"
    else:
        sky_background = "linear-gradient(#0b1026, #1f2a44)"
        text_color = "white"
        time_label = "Night"

    scenario_icons = {
        "normal": "☀️",
        "peak_morning": "🚗",
        "peak_evening": "🚙",
        "school_peak": "🏫",
        "rain": "🌧️",
        "sandstorm": "🌪️",
        "accident": "⚠️",
        "event": "🎉",
        "construction": "🚧"
    }

    scenario_icon = scenario_icons.get(traffic_condition, "🚦")

    def light_color(direction_name):
        if phase == "YELLOW":
            return "yellow"
        if phase == f"{direction_name.upper()}_GREEN":
            return "limegreen"
        return "red"

    north_light = light_color("north")
    south_light = light_color("south")
    east_light = light_color("east")
    west_light = light_color("west")

    infra_labels = {
        "add_lane": "➕ Extra Lane",
        "remove_lane": "➖ Lane Removed",
        "add_bridge": "🌉 Bridge Added",
        "add_underpass": "🚇 Underpass Added",
        "add_roundabout": "🔄 Roundabout Added",
        "add_u_turn": "↩️ U-Turn Added",
        "add_pedestrian_bridge": "🚶 Pedestrian Bridge Added",
        "widen_road": "↔️ Road Widened"
    }

    infra_label = infra_labels.get(infrastructure_change, "None")

    # =============================
    # Direction-based infrastructure placement
    # =============================

    direction_class = f"infra-{direction}"

    if infrastructure_change == "add_bridge":
        infra_visual = f'<div class="infra bridge {direction_class}">BRIDGE</div>'

    elif infrastructure_change == "add_underpass":
        infra_visual = f'<div class="infra underpass {direction_class}">UNDERPASS</div>'

    elif infrastructure_change == "add_roundabout":
        infra_visual = f'<div class="infra roundabout">↻</div>'

    elif infrastructure_change == "add_u_turn":
        infra_visual = f'<div class="infra uturn {direction_class}">↩ U-TURN</div>'

    elif infrastructure_change == "add_pedestrian_bridge":
        infra_visual = f'<div class="infra pedbridge {direction_class}">PEDESTRIAN BRIDGE</div>'

    elif infrastructure_change == "add_lane":
        infra_visual = f'''
        <div class="infra lane-added {direction_class}"></div>
        <div class="infra lane-text {direction_class}">ADDED LANE</div>
        '''

    elif infrastructure_change == "remove_lane":
        infra_visual = f'''
        <div class="infra lane-removed {direction_class}"></div>
        <div class="infra lane-text removed-text {direction_class}">LANE REMOVED</div>
        '''

    elif infrastructure_change == "widen_road":
        infra_visual = f'''
        <div class="infra widened-road {direction_class}"></div>
        <div class="infra lane-text {direction_class}">WIDENED ROAD</div>
        '''

    else:
        infra_visual = ""

    def vertical_cars(count, side_class, emoji):
        cars = ""
        for i in range(count):
            cars += f'<div class="car {side_class}" style="animation-delay:{i * 0.18}s;">{emoji}</div>'
        return cars

    def horizontal_cars(count, side_class, emoji):
        cars = ""
        for i in range(count):
            cars += f'<div class="car {side_class}" style="animation-delay:{i * 0.18}s;">{emoji}</div>'
        return cars

    north_cars = vertical_cars(q_north_display, "north-car", "🚗")
    south_cars = vertical_cars(q_south_display, "south-car", "🚙")
    east_cars = horizontal_cars(q_east_display, "east-car", "🚕")
    west_cars = horizontal_cars(q_west_display, "west-car", "🚘")

    html_scene = f"""
    <div class="scene">
        <div class="top-info">
            <div><b>Intersection:</b> {intersection}</div>
            <div><b>Time:</b> {time_block} ({time_label})</div>
            <div><b>Scenario:</b> {scenario_icon} {traffic_condition}</div>
            <div><b>Infrastructure:</b> {infra_label}</div>
            <div><b>Direction:</b> {direction}</div>
        </div>

        <div class="city">
            <div class="building b1">🏢</div>
            <div class="building b2">🏬</div>
            <div class="building b3">🏫</div>

            <div class="road vertical-road"></div>
            <div class="road horizontal-road"></div>

            <div class="center-box"></div>

            {infra_visual}

            <div class="traffic-light north-light" style="background:{north_light};"></div>
            <div class="traffic-light south-light" style="background:{south_light};"></div>
            <div class="traffic-light east-light" style="background:{east_light};"></div>
            <div class="traffic-light west-light" style="background:{west_light};"></div>

            {north_cars}
            {south_cars}
            {east_cars}
            {west_cars}

            <div class="queue-info north-q">N: {q_north}</div>
            <div class="queue-info south-q">S: {q_south}</div>
            <div class="queue-info east-q">E: {q_east}</div>
            <div class="queue-info west-q">W: {q_west}</div>
        </div>
    </div>

    <style>
        .scene {{
            width: 100%;
            height: 620px;
            background: {sky_background};
            color: {text_color};
            border-radius: 18px;
            overflow: hidden;
            position: relative;
            font-family: Arial, sans-serif;
            border: 2px solid #222;
        }}

        .top-info {{
            position: absolute;
            top: 12px;
            left: 18px;
            right: 18px;
            display: grid;
            grid-template-columns: repeat(5, 1fr);
            gap: 8px;
            font-size: 14px;
            z-index: 30;
            background: rgba(255,255,255,0.20);
            padding: 10px;
            border-radius: 12px;
        }}

        .city {{
            position: absolute;
            left: 50%;
            top: 55%;
            transform: translate(-50%, -50%);
            width: 760px;
            height: 460px;
        }}

        .building {{
            position: absolute;
            font-size: 44px;
            z-index: 3;
        }}

        .b1 {{ left: 40px; top: 35px; }}
        .b2 {{ right: 50px; top: 45px; }}
        .b3 {{ left: 45px; bottom: 35px; }}

        .road {{
            position: absolute;
            background: #333;
            z-index: 1;
        }}

        .vertical-road {{
            width: 150px;
            height: 460px;
            left: 305px;
            top: 0;
        }}

        .horizontal-road {{
            width: 760px;
            height: 150px;
            left: 0;
            top: 155px;
        }}

        .center-box {{
            position: absolute;
            width: 155px;
            height: 155px;
            left: 302px;
            top: 152px;
            background: #444;
            border: 3px dashed #f7f7f7;
            z-index: 2;
        }}

        .traffic-light {{
            position: absolute;
            width: 28px;
            height: 28px;
            border-radius: 50%;
            border: 3px solid #111;
            z-index: 20;
            box-shadow: 0 0 12px white;
        }}

        .north-light {{ left: 365px; top: 125px; }}
        .south-light {{ left: 365px; top: 312px; }}
        .east-light {{ left: 462px; top: 215px; }}
        .west-light {{ left: 270px; top: 215px; }}

        .queue-info {{
            position: absolute;
            font-weight: bold;
            font-size: 15px;
            background: rgba(255,255,255,0.85);
            color: black;
            padding: 5px 9px;
            border-radius: 8px;
            z-index: 25;
        }}

        .north-q {{ left: 470px; top: 95px; }}
        .south-q {{ left: 470px; bottom: 95px; }}
        .east-q {{ right: 120px; top: 315px; }}
        .west-q {{ left: 115px; top: 315px; }}

        .car {{
            position: absolute;
            font-size: 26px;
            z-index: 18;
        }}

        .north-car {{
            left: 330px;
            top: -40px;
            animation: moveNorth 2.5s linear infinite;
        }}

        .south-car {{
            left: 395px;
            bottom: -40px;
            animation: moveSouth 2.5s linear infinite;
        }}

        .east-car {{
            right: -40px;
            top: 185px;
            animation: moveEast 2.5s linear infinite;
        }}

        .west-car {{
            left: -40px;
            top: 245px;
            animation: moveWest 2.5s linear infinite;
        }}

        @keyframes moveNorth {{
            from {{ top: -30px; }}
            to {{ top: 210px; }}
        }}

        @keyframes moveSouth {{
            from {{ bottom: -30px; }}
            to {{ bottom: 210px; }}
        }}

        @keyframes moveEast {{
            from {{ right: -30px; }}
            to {{ right: 385px; }}
        }}

        @keyframes moveWest {{
            from {{ left: -30px; }}
            to {{ left: 385px; }}
        }}

        .infra {{
            position: absolute;
            z-index: 15;
            font-weight: bold;
            text-align: center;
        }}

        .infra-north {{
            left: 250px;
            top: 85px;
        }}

        .infra-south {{
            left: 250px;
            top: 335px;
        }}

        .infra-east {{
            left: 510px;
            top: 205px;
        }}

        .infra-west {{
            left: 60px;
            top: 205px;
        }}

        .infra-all {{
            left: 300px;
            top: 165px;
        }}

        .bridge {{
            width: 260px;
            height: 45px;
            background: rgba(120, 80, 40, 0.90);
            color: white;
            line-height: 45px;
            border-radius: 12px;
            transform: rotate(-6deg);
        }}

        .underpass {{
            width: 240px;
            height: 42px;
            background: rgba(20,20,20,0.88);
            color: white;
            line-height: 42px;
            border-radius: 12px;
        }}

        .roundabout {{
            left: 318px !important;
            top: 165px !important;
            width: 120px;
            height: 120px;
            border: 12px solid #999;
            border-radius: 50%;
            color: white;
            font-size: 52px;
            line-height: 100px;
            background: #666;
        }}

        .uturn {{
            width: 130px;
            height: 38px;
            background: #ffecb3;
            color: #111;
            line-height: 38px;
            border-radius: 10px;
        }}

        .pedbridge {{
            width: 260px;
            height: 30px;
            background: #cfd8dc;
            color: #111;
            line-height: 30px;
            border-radius: 8px;
        }}

        .lane-added {{
            width: 220px;
            height: 18px;
            background: #00e676;
            border: 2px solid white;
            border-radius: 8px;
            opacity: 0.95;
        }}

        .lane-removed {{
            width: 220px;
            height: 18px;
            background: repeating-linear-gradient(
                45deg,
                #ff1744,
                #ff1744 8px,
                #ffffff 8px,
                #ffffff 16px
            );
            border-radius: 8px;
            opacity: 0.95;
        }}

        .widened-road {{
            width: 240px;
            height: 35px;
            background: rgba(180,180,180,0.8);
            border: 3px solid #ffffff;
            border-radius: 12px;
        }}

        .lane-text {{
            margin-top: 22px;
            width: 220px;
            background: rgba(255,255,255,0.9);
            color: #111;
            padding: 5px;
            border-radius: 8px;
        }}

        .removed-text {{
            background: #ffcdd2;
        }}
    </style>
    """

    return html_scene

# =============================
# Dashboard page
# =============================

if page == "Dashboard":

    st_autorefresh(interval=4000, key="traffic_refresh")

    if "live_traffic" not in st.session_state:
        st.session_state.live_traffic = [
            {"location": "Abu Dhabi Corniche & Airport Rd", "wait": 120, "status": "Incident"},
            {"location": "Dubai Marina & JBR Walk", "wait": 140, "status": "Incident"},
            {"location": "Sheikh Zayed Rd & Al Safa", "wait": 90, "status": "Heavy Traffic"},
            {"location": "Yas Island Interchange", "wait": 60, "status": "Congested"},
            {"location": "Al Khail Rd & Business Bay", "wait": 70, "status": "Congested"},
        ]

    import random
    from datetime import datetime

    for item in st.session_state.live_traffic:

        change = random.randint(-10, 15)
        item["wait"] = max(10, item["wait"] + change)

        if item["wait"] < 40:
            item["status"] = "Flowing"
        elif item["wait"] < 80:
            item["status"] = "Heavy Traffic"
        elif item["wait"] < 120:
            item["status"] = "Congested"
        else:
            item["status"] = "Incident"

    # Occasionally add new traffic event
    if random.random() < 0.2:
        st.session_state.live_traffic.append({
            "location": random.choice([
                "Khalifa City Main Rd",
                "Mussafah Industrial Area",
                "Reem Island Bridge"
            ]),
            "wait": random.randint(40, 160),
            "status": "Congested"
        })

    # Keep last 6 events only
    st.session_state.live_traffic = st.session_state.live_traffic[-6:]

    # -----------------------------
    # Page header
    # -----------------------------
    st.markdown(
        """
        <div style="margin-bottom:30px;">
            <p style="color:#00c8ff; letter-spacing:0.45em; font-size:13px; margin-bottom:10px;">
                ABU DHABI — SMART MOBILITY DIVISION
            </p>
            <h1 style="color:#ffffff; font-size:44px; letter-spacing:0.12em; margin:0; font-weight:800;">
                TRAFFIC COMMAND CENTER
            </h1>
            <p style="color:#7f91ad; letter-spacing:0.15em; margin-top:12px; font-size:15px;">
                AI-POWERED TRAFFIC MANAGEMENT · UAE INTERSECTIONS
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )
    # -----------------------------
    # Dashboard CSS
    # -----------------------------
    st.markdown("""
    <style>
    .dashboard-card {
        background:#0b1220;
        border:1px solid #1f2a3a;
        border-radius:16px;
        padding:24px;
        min-height:145px;
    }

    .dashboard-card-blue {
        background:#0b1220;
        border:1px solid #00bfff;
        border-radius:16px;
        padding:24px;
        min-height:145px;
    }

    .card-label {
        color:#7f91ad;
        font-size:14px;
        letter-spacing:0.12em;
        font-weight:700;
    }

    .card-value {
        color:#ffffff;
        font-size:36px;
        font-weight:800;
        margin-top:10px;
    }

    .card-sub {
        color:#7f91ad;
        font-size:15px;
        margin-top:4px;
    }

    .green-text {
        color:#4ade80;
        font-weight:700;
    }

    .traffic-item {
        background:#101722;
        border-radius:12px;
        padding:14px;
        margin-bottom:12px;
    }
    </style>
    """, unsafe_allow_html=True)

    # -----------------------------
    # Top metric cards
    # -----------------------------
    c1, c2, c3, c4 = st.columns(4)

    with c1:
        st.markdown("""
        <div class="dashboard-card-blue">
            <div class="card-label">TOTAL SIMULATIONS</div>
            <div class="card-value">10</div>
            <div class="card-sub">10 completed</div>
            <p class="green-text">↑ 10 done <span style="color:#7f91ad;">vs last period</span></p>
        </div>
        """, unsafe_allow_html=True)

    with c2:
        st.markdown("""
        <div class="dashboard-card">
            <div class="card-label">AVG AI IMPROVEMENT</div>
            <div class="card-value">35.6%</div>
            <div class="card-sub">vs fixed signals</div>
            <p class="green-text">↑ 35.6% better <span style="color:#7f91ad;">vs last period</span></p>
        </div>
        """, unsafe_allow_html=True)

    with c3:
        st.markdown("""
        <div class="dashboard-card">
            <div class="card-label">WAIT TIME SAVED</div>
            <div class="card-value">31s</div>
            <div class="card-sub">per vehicle avg</div>
            <p class="green-text">↑ 31s faster <span style="color:#7f91ad;">vs last period</span></p>
        </div>
        """, unsafe_allow_html=True)

    with c4:
        st.markdown("""
        <div class="dashboard-card">
            <div class="card-label">INFRA TESTS</div>
            <div class="card-value">18</div>
            <div class="card-sub">6 recommended</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # -----------------------------
    # Main dashboard layout
    # -----------------------------
    graph_col, feed_col = st.columns([2.3, 1.1], gap="large")

    # =============================
    # LEFT: Wait time graph
    # =============================
    with graph_col:

        st.markdown("""
        <div style="
            background:#0b1220;
            border:1px solid #1f2a3a;
            border-radius:18px;
            padding:24px;
        ">
            <h3 style="color:#ffffff; margin-bottom:0;">Avg Wait Time Comparison</h3>
            <p style="color:#7f91ad; margin-top:5px;">
                Fixed signals vs AI-adaptive control
            </p>
        </div>
        """, unsafe_allow_html=True)

        # Data for graph.
        hours = ["6AM", "7AM", "8AM", "9AM", "10AM", "11AM", "12PM", "1PM",
                 "2PM", "3PM", "4PM", "5PM", "6PM", "7PM", "8PM"]

        fixed_signals = [45, 70, 96, 88, 56, 48, 62, 70, 58, 65, 82, 98, 92, 68, 42]
        ai_adaptive = [32, 42, 52, 49, 36, 30, 38, 42, 36, 39, 46, 55, 50, 40, 28]

        # Plotly chart.
        fig = go.Figure()

        fig.add_trace(go.Scatter(
            x=hours,
            y=fixed_signals,
            mode="lines+markers",
            name="Fixed Signals",
            line=dict(color="#ff4b4b", width=3),
            fill="tozeroy",
            fillcolor="rgba(255,75,75,0.15)"
        ))

        fig.add_trace(go.Scatter(
            x=hours,
            y=ai_adaptive,
            mode="lines+markers",
            name="AI Adaptive",
            line=dict(color="#f59e0b", width=3),
            fill="tozeroy",
            fillcolor="rgba(245,158,11,0.12)"
        ))

        fig.update_layout(
            height=430,
            paper_bgcolor="#0b1220",
            plot_bgcolor="#0b1220",
            font=dict(color="#94a3b8"),
            margin=dict(l=30, r=30, t=30, b=30),
            legend=dict(
                orientation="h",
                y=-0.2,
                x=0.35
            ),
            xaxis=dict(
                gridcolor="#1f2a3a",
                showline=False
            ),
            yaxis=dict(
                gridcolor="#1f2a3a",
                ticksuffix="s",
                range=[0, 105]
            )
        )

        st.plotly_chart(fig, use_container_width=True)

    # Refresh dashboard feed every 5 seconds
    st_autorefresh(interval=5000, key="traffic_feed_refresh")

    # =============================
    # RIGHT: Live traffic feed
    # =============================
    with feed_col:

        st.markdown("### 〽️ Live Traffic Feed")
        st.caption("● LIVE — simulated real-time traffic")

        for item in st.session_state.live_traffic:

            if item["status"] == "Flowing":
                color = "#4ade80"
                icon = "✅"
            elif item["status"] == "Heavy Traffic":
                color = "#facc15"
                icon = "⚠️"
            else:
                color = "#ff7b7b"
                icon = "⚠️"

            st.markdown(
                f"""
                <div style="
                    background:#101722;
                    border-radius:12px;
                    padding:14px;
                    margin-bottom:12px;
                    border:1px solid #1f2a3a;
                ">
                    <b style="color:#ffffff;">{icon} {item['location']}</b><br>
                    <span style="color:#7f91ad;">
                        Wait: {item['wait']}s · {datetime.now().strftime("%H:%M:%S")}
                    </span>
                    <span style="float:right; color:{color}; font-weight:700;">
                        {item['status']}
                    </span>
                </div>
                """,
                unsafe_allow_html=True
            )

# =============================
# Simulation page
# =============================

elif page == "Simulation":

    st.markdown("## Simulation")
    st.write("Run the traffic simulation and view the animated intersection output.")

    if "simulation_stop_requested" not in st.session_state:
        st.session_state.simulation_stop_requested = False

    left_col, right_col = st.columns([1, 3], gap="large")

    with left_col:

        st.markdown("### Simulation Configuration")

        intersection = get_intersection_input("sim_intersection")

        scenario = get_json_scenario_input("sim_scenario")
        scenario = scenario.replace(" ", "_")

        time_block = get_time_block_input("sim_time_block")

        adaptive = st.toggle(
            "Adaptive Signals",
            value=True,
            key="sim_adaptive"
        )

        st.markdown("### Infrastructure Visual Option")

        infrastructure_change = get_infrastructure_change_input("sim_infrastructure_change")
        direction = get_direction_input("sim_direction")

        run_sim = st.button(
            "Run Simulation",
            key="run_simulation_button",
            use_container_width=True
        )

        stop_sim = st.button(
            "Stop Animation",
            key="stop_simulation_button",
            use_container_width=True
        )

        if stop_sim:
            st.session_state.simulation_stop_requested = True

    with right_col:

        st.markdown("### Animated Simulation View")

        if not run_sim:
            st.info("Choose simulation settings on the left, then click Run Simulation.")

        if run_sim:

            st.session_state.simulation_stop_requested = False

            if scenario == "peak_morning" and time_block not in ["07:00-08:00", "08:00-09:00"]:
                st.error("Please choose a valid time block as peak morning traffic conditions can only be tested during 07:00-09:00.")
                st.stop()

            if scenario == "peak_evening" and time_block not in [
                "15:00-16:00",
                "16:00-17:00",
                "17:00-18:00",
                "18:00-19:00"
            ]:
                st.error("Please choose a valid time block as peak evening traffic conditions can only be tested during 15:00-19:00.")
                st.stop()

            if scenario == "school_peak" and time_block not in ["07:00-08:00", "15:00-16:00"]:
                st.error("Please choose a valid time block as school peak traffic conditions can only be tested during 07:00-08:00 or 15:00-16:00.")
                st.stop()

            north, south, east, west = load_csv_row(
                CSV_FILE,
                intersection,
                scenario,
                time_block
            )

            sim_north, sim_south, sim_east, sim_west = apply_infrastructure_planner_change(
                north,
                south,
                east,
                west,
                infrastructure_change,
                direction,
                scenario
            )

            stats = run_simulation(
                sim_north,
                sim_south,
                sim_east,
                sim_west,
                adaptive=adaptive
            )

            summary = summarize(stats)

            # =============================
            # Show results BEFORE animation
            # =============================

            st.markdown("### Simulation Summary Results")

            wait_col1, wait_col2, wait_col3, wait_col4 = st.columns(4)
            wait_col1.metric("North Avg Wait", f"{summary['avg_wait_north']:.2f} min")
            wait_col2.metric("South Avg Wait", f"{summary['avg_wait_south']:.2f} min")
            wait_col3.metric("East Avg Wait", f"{summary['avg_wait_east']:.2f} min")
            wait_col4.metric("West Avg Wait", f"{summary['avg_wait_west']:.2f} min")

            queue_col1, queue_col2, queue_col3, queue_col4 = st.columns(4)
            queue_col1.metric("North Max Queue", summary["max_q_north"])
            queue_col2.metric("South Max Queue", summary["max_q_south"])
            queue_col3.metric("East Max Queue", summary["max_q_east"])
            queue_col4.metric("West Max Queue", summary["max_q_west"])

            served_col1, served_col2, served_col3, served_col4 = st.columns(4)
            served_col1.metric("North Served", summary["served_north"])
            served_col2.metric("South Served", summary["served_south"])
            served_col3.metric("East Served", summary["served_east"])
            served_col4.metric("West Served", summary["served_west"])

            generated_col1, generated_col2, generated_col3, generated_col4 = st.columns(4)
            generated_col1.metric("North Generated", summary["generated_north"])
            generated_col2.metric("South Generated", summary["generated_south"])
            generated_col3.metric("East Generated", summary["generated_east"])
            generated_col4.metric("West Generated", summary["generated_west"])

            total_col1, total_col2 = st.columns(2)
            total_col1.metric("Total Arrived", summary["total_arrived"])
            total_col2.metric("Total Throughput", summary["total_served"])

            st.markdown("### Infrastructure Visual in Animation")
            st.info(
                f"Showing `{infrastructure_change}` applied to `{direction}`."
            )

            # =============================
            # Animation AFTER results
            # =============================

            if hasattr(stats, "history"):

                plot_area = st.empty()

                for frame in stats.history:

                    if st.session_state.simulation_stop_requested:
                        st.warning("Animation stopped.")
                        break

                    scene = render_intersection_html(
                        frame,
                        scenario,
                        infrastructure_change,
                        time_block,
                        intersection,
                        direction
                    )

                    plot_area.empty()

                    with plot_area:
                        html(scene, height=650)

                    time.sleep(0.08)

            else:
                st.warning("Animation history is missing. Check traffic_model.py.")

            st.markdown("### Detailed Simulation Output")
            st.write(summary)

# =============================
# Infrastructure page
# =============================

elif page == "Infrastructure":

    # =============================
    # Infrastructure preview image with direction overlay
    # =============================

    def get_infrastructure_preview_image(change_type, direction):
        # This dictionary connects each infrastructure decision to its image file.
        preview_images = {
            "add_lane": "images/add_lane.png",
            "remove_lane": "images/remove_lane.png",
            "add_bridge": "images/add_bridge.png",
            "add_underpass": "images/add_underpass.png",
            "add_roundabout": "images/add_roundabout.png",
            "add_u_turn": "images/add_u_turn.png",
            "add_pedestrian_bridge": "images/add_pedestrian_bridge.png",
            "widen_road": "images/widen_road.png",
        }

        # Pick the correct image based on the selected infrastructure change.
        image_path = preview_images.get(change_type, "images/add_lane.png")

        # Open the selected image.
        image = Image.open(image_path).convert("RGBA")

        # Create a drawing layer on top of the image.
        draw = ImageDraw.Draw(image)

        # Get image size so arrows are placed correctly.
        width, height = image.size

        # Arrow color: bright cyan/blue.
        arrow_color = (0, 200, 255, 255)

        # Arrow thickness.
        arrow_width = 12

        # This helper draws a line with a simple arrow head.
        def draw_arrow(start, end):
            # Draw the main arrow line.
            draw.line([start, end], fill=arrow_color, width=arrow_width)

            # Draw a simple arrow head.
            x1, y1 = start
            x2, y2 = end

            arrow_size = 28

            if direction == "north":
                draw.polygon(
                    [(x2, y2), (x2 - arrow_size, y2 + arrow_size), (x2 + arrow_size, y2 + arrow_size)],
                    fill=arrow_color
                )

            elif direction == "south":
                draw.polygon(
                    [(x2, y2), (x2 - arrow_size, y2 - arrow_size), (x2 + arrow_size, y2 - arrow_size)],
                    fill=arrow_color
                )

            elif direction == "east":
                draw.polygon(
                    [(x2, y2), (x2 - arrow_size, y2 - arrow_size), (x2 - arrow_size, y2 + arrow_size)],
                    fill=arrow_color
                )

            elif direction == "west":
                draw.polygon(
                    [(x2, y2), (x2 + arrow_size, y2 - arrow_size), (x2 + arrow_size, y2 + arrow_size)],
                    fill=arrow_color
                )

        # Center point of image.
        center_x = width // 2
        center_y = height // 2

        # Draw arrow depending on selected direction.
        if direction == "north":
            draw_arrow((center_x, center_y), (center_x, height // 4))

        elif direction == "south":
            draw_arrow((center_x, center_y), (center_x, 3 * height // 4))

        elif direction == "east":
            draw_arrow((center_x, center_y), (3 * width // 4, center_y))

        elif direction == "west":
            draw_arrow((center_x, center_y), (width // 4, center_y))

        elif direction == "all":
            # For all directions, draw four separate arrows.
            draw.line([(center_x, center_y), (center_x, height // 4)], fill=arrow_color, width=arrow_width)
            draw.line([(center_x, center_y), (center_x, 3 * height // 4)], fill=arrow_color, width=arrow_width)
            draw.line([(center_x, center_y), (3 * width // 4, center_y)], fill=arrow_color, width=arrow_width)
            draw.line([(center_x, center_y), (width // 4, center_y)], fill=arrow_color, width=arrow_width)

        # Return the final image with overlay.
        return image

    # -----------------------------
    # Session state setup
    # -----------------------------
    # Stores all completed infrastructure tests.
    if "infrastructure_history" not in st.session_state:
        st.session_state.infrastructure_history = load_infrastructure_history()

    # Stores the selected history test.
    if "selected_infrastructure_test" not in st.session_state:
        st.session_state.selected_infrastructure_test = None


    # -----------------------------
    # Page header
    # -----------------------------
    st.markdown("""
    <h1 style="margin-bottom:0;">Infrastructure Planner</h1>
    <p style="color:#7f91ad; font-size:18px; margin-top:6px;">
        Test infrastructure changes and see their impact instantly
    </p>
    """, unsafe_allow_html=True)

    # -----------------------------
    # Full-width layout styling
    # -----------------------------
    st.markdown("""
    <style>
    .main .block-container {
        padding-left: 2rem;
        padding-right: 2rem;
        max-width: 100%;
    }
    </style>
    """, unsafe_allow_html=True)

    # -----------------------------
    # Main layout
    # -----------------------------
    # Left column = controls.
    # Right column = map and history before running.
    left_col, right_col = st.columns([1, 3], gap="large")

    # =============================
    # LEFT SIDE: TEST CONFIGURATION
    # =============================
    with left_col:

        st.markdown("### 🏗️ Test Configuration")
        st.write("Choose the infrastructure test settings")

        # Test name.
        test_name = st.text_input(
            "Test Name",
            placeholder="Example: Morning bridge test",
            key="infra_test_name"
        )

        # Intersection dropdown.
        intersection = get_intersection_input("infra_intersection")

        # Infrastructure change dropdown.
        change_type = get_infrastructure_change_input("infra_change_type")

        # Direction and scenario side by side.
        dir_col, scen_col = st.columns(2)

        with dir_col:
            direction = get_direction_input("infra_direction")

        with scen_col:
            scenario = get_json_scenario_input("infra_scenario")

        traffic_condition = scenario

        # Time block dropdown.
        time_block = get_time_block_input("infra_time_block")

        # Adaptive signals toggle.
        adaptive = st.toggle(
            "Adaptive Signals",
            value=True,
            key="infra_adaptive"
        )

        # Run button.
        run_test = st.button(
            "↕ Run Impact Test",
            key="run_infrastructure_test",
            use_container_width=True
        )

    traffic_condition = scenario

    # =============================
    # RIGHT SIDE: MAP + HISTORY
    # =============================
    with right_col:

        st.markdown("### 🗺️ Live OSM Road Network")
        st.write("Real-world data · OpenStreetMap")

        # Real OpenStreetMap map.
        render_real_osm_map(intersection)

        # Network data underneath the map.
        with st.container(border=True):
            n1, n2, n3 = st.columns(3)

            with n1:
                st.caption("DATA SOURCE")
                st.markdown("**OpenStreetMap**")

            with n2:
                st.caption("NETWORK")
                st.markdown("**SUMO-compatible**")

            with n3:
                st.caption("TOPOLOGY")
                st.markdown("**Real geometry**")

        # History shows under the map before running.
        if not run_test:
            with st.container(border=True):
                render_infrastructure_history_list("top")

    # =============================
    # SELECTED HISTORY RESULT
    # =============================
    # This appears when the user clicks a previous saved test.
    # It does NOT show a loading screen.
    # It does NOT rerun the simulation.
    if st.session_state.selected_infrastructure_test is not None and not run_test:

        selected = st.session_state.selected_infrastructure_test

        # Percentage banner.
        html(f"""
        <div style="
            background:#0e2a36;
            border-radius:18px;
            padding:30px;
            font-family:Arial, sans-serif;
            margin-top:28px;
            border:1px solid #16465c;
        ">
            <div style="display:flex; align-items:center; gap:28px;">
                <div style="
                    background:#07111f;
                    color:#22c7ff;
                    border-radius:18px;
                    width:90px;
                    height:90px;
                    display:flex;
                    align-items:center;
                    justify-content:center;
                    font-size:42px;
                ">↗</div>

                <div>
                    <h1 style="color:#22c7ff; margin:0; font-size:48px;">
                        {selected['improvement_percent']:.2f}%
                        <span style="
                            font-size:18px;
                            border:1px solid #1d8db8;
                            border-radius:10px;
                            padding:8px 14px;
                            margin-left:14px;
                        ">
                            {selected['recommendation']}
                        </span>
                    </h1>

                    <p style="color:#8aa0bf; font-size:18px; margin-top:10px;">
                        Estimated cost:
                        <span style="color:#ffffff; font-weight:bold;">
                            {selected['cost_estimate_aed'] / 1_000_000:.1f}M AED
                        </span>
                    </p>
                </div>
            </div>
        </div>
        """, height=190)

        # Before/after metric cards.
        html(f"""
        <div style="
            display:grid;
            grid-template-columns:repeat(4, 1fr);
            gap:20px;
            font-family:Arial, sans-serif;
            margin-top:24px;
        ">
            <div style="background:#0b1220; border:1px solid #1f2a3a; border-radius:18px; padding:28px;">
                <div style="font-size:26px; color:#ff6b6b;">⏱</div>
                <h1 style="color:#ffffff;">{selected['before_wait_time'] * 60:.0f}s</h1>
                <p style="color:#94a3b8;">Before Wait</p>
            </div>

            <div style="background:#0b1220; border:1px solid #1f2a3a; border-radius:18px; padding:28px;">
                <div style="font-size:26px; color:#4ade80;">⏱</div>
                <h1 style="color:#ffffff;">{selected['after_wait_time'] * 60:.0f}s</h1>
                <p style="color:#94a3b8;">After Wait</p>
            </div>

            <div style="background:#0b1220; border:1px solid #1f2a3a; border-radius:18px; padding:28px;">
                <div style="font-size:26px; color:#ff6b6b;">🚗</div>
                <h1 style="color:#ffffff;">{selected['before_throughput']} v/h</h1>
                <p style="color:#94a3b8;">Before Flow</p>
            </div>

            <div style="background:#0b1220; border:1px solid #1f2a3a; border-radius:18px; padding:28px;">
                <div style="font-size:26px; color:#4ade80;">🚗</div>
                <h1 style="color:#ffffff;">{selected['after_throughput']} v/h</h1>
                <p style="color:#94a3b8;">After Flow</p>
            </div>
        </div>
        """, height=230)

        # Cost breakdown from saved result.
        cost_estimate_aed = selected["cost_estimate_aed"]

        construction = cost_estimate_aed * 0.53
        materials = cost_estimate_aed * 0.24
        permits = cost_estimate_aed * 0.08
        workforce = cost_estimate_aed * 0.10
        contingency = cost_estimate_aed * 0.05

        html(f"""
        <div style="
            background:#0b1220;
            border:1px solid #1f2a3a;
            border-radius:20px;
            padding:34px;
            font-family:Arial, sans-serif;
            margin-top:28px;
        ">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <h2 style="color:#ffffff; margin:0;">💳 Cost Estimate Breakdown</h2>
                <h1 style="color:#22c7ff; margin:0;">{cost_estimate_aed / 1_000_000:.1f}M AED</h1>
            </div>

            <p style="color:#8aa0bf; font-size:18px; line-height:1.5; margin-top:30px; margin-bottom:34px;">
                This estimate reflects typical Abu Dhabi municipality project costs, including design approval,
                construction, handover, traffic diversion complexity, and material availability.
            </p>

            <h3 style="color:#ffffff;">Construction Works — {construction / 1_000_000:.1f}M AED</h3>
            <progress value="53" max="100" style="width:100%; height:14px;"></progress>

            <h3 style="color:#ffffff;">Materials & Equipment — {materials / 1_000_000:.1f}M AED</h3>
            <progress value="24" max="100" style="width:100%; height:14px;"></progress>

            <h3 style="color:#ffffff;">Permits & Studies — {permits / 1_000_000:.1f}M AED</h3>
            <progress value="8" max="100" style="width:100%; height:14px;"></progress>

            <h3 style="color:#ffffff;">Workforce & Safety — {workforce / 1_000_000:.1f}M AED</h3>
            <progress value="10" max="100" style="width:100%; height:14px;"></progress>

            <h3 style="color:#ffffff;">Contingency Reserve — {contingency / 1_000_000:.1f}M AED</h3>
            <progress value="5" max="100" style="width:100%; height:14px;"></progress>
        </div>
        """, height=760)

        # AI analysis only.
        html(f"""
        <div style="
            background:#0b1220;
            border:1px solid #1f2a3a;
            border-radius:20px;
            padding:34px;
            font-family:Arial, sans-serif;
            margin-top:28px;
        ">
            <h2 style="color:#ffffff;">⚡ AI Analysis</h2>
            <p style="color:#8aa0bf; font-size:20px; line-height:1.7;">
                {selected['ai_analysis']}
            </p>
        </div>
        """, height=330)

    # =============================
    # RUN NEW TEST
    # =============================
    if run_test:

        # Test name is required.
        if test_name.strip() == "":
            st.error("Please enter a test name.")
            st.stop()

        # -----------------------------
        # Scenario time validation
        # -----------------------------
        # peak_morning is only allowed from 07:00-09:00.
        # peak_evening is only allowed from 15:00-19:00.
        # school_peak is only allowed from 07:00-08:00 and 15:00-16:00.

        if scenario == "peak_morning" and time_block not in ["07:00-08:00", "08:00-09:00"]:
            st.error(
                "Please choose a valid time block as peak morning traffic conditions can only be tested during 07:00-09:00.")
            st.stop()

        if scenario == "peak_evening" and time_block not in [
            "15:00-16:00",
            "16:00-17:00",
            "17:00-18:00",
            "18:00-19:00"
        ]:
            st.error(
                "Please choose a valid time block as peak evening traffic conditions can only be tested during 15:00-19:00.")
            st.stop()

        if scenario == "school_peak" and time_block not in ["07:00-08:00", "15:00-16:00"]:
            st.error(
                "Please choose a valid time block as school peak traffic conditions can only be tested during 07:00-08:00 or 15:00-16:00.")
            st.stop()

        # Clear selected history because user is running a new test.
        st.session_state.selected_infrastructure_test = None

        # Loading screen.
        loading_placeholder = st.empty()

        with loading_placeholder:
            html(f"""
            <div style="
                background:#0b1220;
                border-radius:18px;
                padding:70px;
                text-align:center;
                border:1px solid #8a6a18;
                font-family:Arial, sans-serif;
            ">
                <div style="
                    border:6px solid #1f2a3a;
                    border-top:6px solid #facc15;
                    border-radius:50%;
                    width:60px;
                    height:60px;
                    margin:auto;
                    animation:spin 1s linear infinite;
                "></div>

                <h2 style="color:#ffffff; margin-top:25px;">
                    Analyzing Infrastructure Impact
                </h2>

                <p style="color:#94a3b8; font-size:18px;">
                    Simulating changes at {intersection}...
                </p>
            </div>

            <style>
            @keyframes spin {{
                0% {{ transform: rotate(0deg); }}
                100% {{ transform: rotate(360deg); }}
            }}
            </style>
            """, height=330)

        # Keeps loading visible for a few seconds.
        time.sleep(2.5)

        # Load traffic values from CSV.
        north, south, east, west = load_csv_row(
            CSV_FILE,
            intersection,
            traffic_condition,
            time_block
        )

        # Run before simulation.
        before_stats = run_simulation(
            north,
            south,
            east,
            west,
            adaptive=adaptive
        )
        before = summarize(before_stats)

        # Apply infrastructure change.
        new_north, new_south, new_east, new_west = apply_infrastructure_planner_change(
            north,
            south,
            east,
            west,
            change_type,
            direction,
            scenario
        )

        # Run after simulation.
        after_stats = run_simulation(
            new_north,
            new_south,
            new_east,
            new_west,
            adaptive=adaptive
        )
        after = summarize(after_stats)

        # Remove loading screen.
        loading_placeholder.empty()

        # Calculate average wait before.
        before_wait = (
            before["avg_wait_north"] +
            before["avg_wait_south"] +
            before["avg_wait_east"] +
            before["avg_wait_west"]
        ) / 4

        # Calculate average wait after.
        after_wait = (
            after["avg_wait_north"] +
            after["avg_wait_south"] +
            after["avg_wait_east"] +
            after["avg_wait_west"]
        ) / 4

        # Calculate improvement percentage.
        if before_wait == 0:
            improvement_percent = 0
        else:
            improvement_percent = ((before_wait - after_wait) / before_wait) * 100

        # Cost estimates.
        cost_estimates = {
            "add_lane": 900000,
            "remove_lane": 300000,
            "add_bridge": 7500000,
            "add_underpass": 9500000,
            "add_roundabout": 2500000,
            "add_u_turn": 650000,
            "add_pedestrian_bridge": 1200000,
            "widen_road": 1800000,
        }

        cost_estimate_aed = cost_estimates.get(change_type, 0)

        # Recommendation logic.
        if improvement_percent >= 30 and cost_estimate_aed <= 3000000:
            recommendation = "strongly_recommended"
        elif improvement_percent >= 15:
            recommendation = "recommended"
        elif improvement_percent > 0:
            recommendation = "neutral"
        else:
            recommendation = "not_recommended"

        # AI analysis text.
        ai_analysis = (
            f"The infrastructure change '{change_type}' was tested at {intersection} "
            f"under the '{scenario}' scenario during {time_block}. "
            f"The average wait time changed from {before_wait:.2f} minutes "
            f"to {after_wait:.2f} minutes. "
            f"The improvement was {improvement_percent:.2f}%. "
            f"The estimated cost is AED {cost_estimate_aed:,.0f}. "
            f"The final recommendation is '{recommendation}'."
        )

        # Save completed test as a dictionary.
        infrastructure_test = {
            "name": test_name,
            "intersection": intersection,
            "change_type": change_type,
            "direction": direction,
            "scenario": scenario,
            "before_wait_time": before_wait,
            "after_wait_time": after_wait,
            "before_throughput": before["total_served"],
            "after_throughput": after["total_served"],
            "cost_estimate_aed": cost_estimate_aed,
            "improvement_percent": improvement_percent,
            "recommendation": recommendation,
            "ai_analysis": ai_analysis,
            "status": "completed"
        }

        # Save result to history.
        st.session_state.infrastructure_history.insert(0, infrastructure_test)

        # Save history permanently to infrastructure_history.json.
        save_infrastructure_history(st.session_state.infrastructure_history)

        # Keep selected history empty because this is a NEW real-time run.
        st.session_state.selected_infrastructure_test = None

        # =============================
        # REAL-TIME RUN RESULT DISPLAY
        # =============================
        # This is ONLY for when the user clicks Run Impact Test.
        # This is different from clicking a saved history item.

        # -----------------------------
        # Percentage result banner
        # -----------------------------
        html(f"""
        <div style="
            background:#0e2a36;
            border-radius:18px;
            padding:30px;
            font-family:Arial, sans-serif;
            margin-top:28px;
            border:1px solid #16465c;
        ">
            <div style="display:flex; align-items:center; gap:28px;">
                <div style="
                    background:#07111f;
                    color:#22c7ff;
                    border-radius:18px;
                    width:90px;
                    height:90px;
                    display:flex;
                    align-items:center;
                    justify-content:center;
                    font-size:42px;
                ">↗</div>

                <div>
                    <h1 style="color:#22c7ff; margin:0; font-size:48px;">
                        {improvement_percent:.2f}%
                        <span style="
                            font-size:18px;
                            border:1px solid #1d8db8;
                            border-radius:10px;
                            padding:8px 14px;
                            margin-left:14px;
                        ">
                            {recommendation}
                        </span>
                    </h1>

                    <p style="color:#8aa0bf; font-size:18px; margin-top:10px;">
                        Estimated cost:
                        <span style="color:#ffffff; font-weight:bold;">
                            {cost_estimate_aed / 1_000_000:.1f}M AED
                        </span>
                    </p>
                </div>
            </div>
        </div>
        """, height=190)

        # -----------------------------
        # Before / after metric cards
        # -----------------------------
        html(f"""
        <div style="
            display:grid;
            grid-template-columns:repeat(4, 1fr);
            gap:20px;
            font-family:Arial, sans-serif;
            margin-top:24px;
        ">
            <div style="background:#0b1220; border:1px solid #1f2a3a; border-radius:18px; padding:28px;">
                <div style="font-size:26px; color:#ff6b6b;">⏱</div>
                <h1 style="color:#ffffff;">{before_wait * 60:.0f}s</h1>
                <p style="color:#94a3b8;">Before Wait</p>
            </div>

            <div style="background:#0b1220; border:1px solid #1f2a3a; border-radius:18px; padding:28px;">
                <div style="font-size:26px; color:#4ade80;">⏱</div>
                <h1 style="color:#ffffff;">{after_wait * 60:.0f}s</h1>
                <p style="color:#94a3b8;">After Wait</p>
            </div>

            <div style="background:#0b1220; border:1px solid #1f2a3a; border-radius:18px; padding:28px;">
                <div style="font-size:26px; color:#ff6b6b;">🚗</div>
                <h1 style="color:#ffffff;">{before['total_served']} v/h</h1>
                <p style="color:#94a3b8;">Before Flow</p>
            </div>

            <div style="background:#0b1220; border:1px solid #1f2a3a; border-radius:18px; padding:28px;">
                <div style="font-size:26px; color:#4ade80;">🚗</div>
                <h1 style="color:#ffffff;">{after['total_served']} v/h</h1>
                <p style="color:#94a3b8;">After Flow</p>
            </div>
        </div>
        """, height=230)

        # -----------------------------
        # Infrastructure Map Preview
        # -----------------------------
        # This shows the image that matches the selected infrastructure decision.
        # It also overlays the selected direction on top of the image.

        st.markdown("## 🗺️ Infrastructure Map Preview")
        st.write("AI-style visual of the planned infrastructure change")

        # Create preview image based on selected change_type and direction.
        preview_image = get_infrastructure_preview_image(change_type, direction)

        # Display the final preview image.
        st.image(
            preview_image,
            use_container_width=True
        )

        # -----------------------------
        # Cost Estimate Breakdown
        # -----------------------------
        construction = cost_estimate_aed * 0.53
        materials = cost_estimate_aed * 0.24
        permits = cost_estimate_aed * 0.08
        workforce = cost_estimate_aed * 0.10
        contingency = cost_estimate_aed * 0.05

        html(f"""
        <div style="
            background:#0b1220;
            border:1px solid #1f2a3a;
            border-radius:20px;
            padding:34px;
            font-family:Arial, sans-serif;
            margin-top:28px;
        ">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <h2 style="color:#ffffff; margin:0;">💳 Cost Estimate Breakdown</h2>
                <h1 style="color:#22c7ff; margin:0;">{cost_estimate_aed / 1_000_000:.1f}M AED</h1>
            </div>

            <p style="color:#8aa0bf; font-size:18px; line-height:1.5; margin-top:30px; margin-bottom:34px;">
                This estimate reflects typical Abu Dhabi municipality project costs, including all phases from
                design approval to final handover. Prices vary based on site conditions, traffic diversion
                complexity, and material availability.
            </p>

            <h3 style="color:#ffffff;">Construction Works — {construction / 1_000_000:.1f}M AED</h3>
            <progress value="53" max="100" style="width:100%; height:14px;"></progress>

            <h3 style="color:#ffffff;">Materials & Equipment — {materials / 1_000_000:.1f}M AED</h3>
            <progress value="24" max="100" style="width:100%; height:14px;"></progress>

            <h3 style="color:#ffffff;">Permits & Studies — {permits / 1_000_000:.1f}M AED</h3>
            <progress value="8" max="100" style="width:100%; height:14px;"></progress>

            <h3 style="color:#ffffff;">Workforce & Safety — {workforce / 1_000_000:.1f}M AED</h3>
            <progress value="10" max="100" style="width:100%; height:14px;"></progress>

            <h3 style="color:#ffffff;">Contingency Reserve — {contingency / 1_000_000:.1f}M AED</h3>
            <progress value="5" max="100" style="width:100%; height:14px;"></progress>
        </div>
        """, height=760)

        # -----------------------------
        # Full AI Analysis
        # -----------------------------
        # This belongs to the REAL-TIME RUN result.
        # It includes why it works, risks, and alternatives.
        html(f"""
        <div style="
            background:#0b1220;
            border:1px solid #1f2a3a;
            border-radius:20px;
            padding:34px;
            font-family:Arial, sans-serif;
            margin-top:28px;
        ">
            <h2 style="color:#ffffff; margin-top:0;">⚡ AI Analysis</h2>

            <p style="color:#8aa0bf; font-size:20px; line-height:1.7;">
                {ai_analysis}
            </p>

            <hr style="border:0; border-top:1px solid #1f2a3a; margin:30px 0;">

            <h3 style="color:#ffffff;">💡 WHY IT WORKS</h3>
            <p style="color:#8aa0bf; font-size:19px; line-height:1.7;">
                The selected infrastructure change can improve road capacity, reduce queue buildup,
                and support smoother vehicle movement during busy traffic conditions.
            </p>

            <hr style="border:0; border-top:1px solid #1f2a3a; margin:30px 0;">

            <h3 style="color:#ffffff;">🛡️ RISKS & CHALLENGES</h3>
            <p style="color:#8aa0bf; font-size:18px; line-height:1.9;">1. Construction disruptions leading to temporary traffic congestion</p>
            <p style="color:#8aa0bf; font-size:18px; line-height:1.9;">2. Potential topology issues if lane connections are not properly evaluated</p>
            <p style="color:#8aa0bf; font-size:18px; line-height:1.9;">3. Risk of network disconnection if the new design is not integrated correctly</p>
            <p style="color:#8aa0bf; font-size:18px; line-height:1.9;">4. Environmental impacts and public resistance during construction</p>

            <hr style="border:0; border-top:1px solid #1f2a3a; margin:30px 0;">

            <h3 style="color:#ffffff;">🔀 ALTERNATIVE SOLUTIONS</h3>
            <p style="color:#8aa0bf; font-size:18px; line-height:1.9;">1. Adaptive traffic signal timing</p>
            <p style="color:#8aa0bf; font-size:18px; line-height:1.9;">2. Dedicated U-turn lane</p>
            <p style="color:#8aa0bf; font-size:18px; line-height:1.9;">3. Flyover or underpass at high-demand intersections</p>
        </div>
        """, height=1050)

        # -----------------------------
        # History moves to bottom after running
        # -----------------------------
        with st.container(border=True):
            render_infrastructure_history_list("bottom")

# =============================
# Analytics page
# =============================

elif page == "Analytics":

    # Page header
    st.markdown("""
    <h1 style="margin-bottom: 0;">Analytics</h1>
    <p style="color:#7f91ad; font-size:18px; margin-top:5px;">
        Analyze traffic performance and compare infrastructure decisions
    </p>
    """, unsafe_allow_html=True)

    # Page width fix
    st.markdown("""
    <style>
    .main .block-container {
        padding-left: 2rem;
        padding-right: 2rem;
        max-width: 100%;
    }
    </style>
    """, unsafe_allow_html=True)

    # Left = controls, Right = graph
    left_col, right_col = st.columns([1, 3], gap="large")

    # =============================
    # LEFT SIDE: Analytics Controls
    # =============================
    with left_col:

        st.markdown("### 📊 Analytics Configuration")

        # Choose intersection
        intersection = get_intersection_input("analytics_intersection")

        # Choose infrastructure decision
        change_type = get_infrastructure_change_input("analytics_change_type")

        # Choose direction
        direction = get_direction_input("analytics_direction")

        # Choose scenario
        scenario = get_json_scenario_input("analytics_scenario")

        # Choose time block
        time_block = get_time_block_input("analytics_time_block")

        # Adaptive toggle
        adaptive = st.toggle(
            "Adaptive Signals",
            value=True,
            key="analytics_adaptive"
        )

        traffic_condition = scenario

        # Load CSV row
        north, south, east, west = load_csv_row(
            CSV_FILE,
            intersection,
            traffic_condition,
            time_block
        )

        # Run analytics button
        run_analytics = st.button(
            "📈 Run Analytics",
            key="run_analytics_button",
            use_container_width=True
        )

    # =============================
    # RIGHT SIDE: Linear Regression Graph
    # =============================
    with right_col:

        st.markdown("### 📈 Linear Regression Model")

        if run_analytics:

            # -----------------------------
            # Scenario time validation
            # -----------------------------
            # peak_morning is only allowed from 07:00-09:00.
            # peak_evening is only allowed from 15:00-19:00.
            # school_peak is only allowed from 07:00-08:00 and 15:00-16:00.

            if scenario == "peak_morning" and time_block not in ["07:00-08:00", "08:00-09:00"]:
                st.error("Please choose a valid time block as peak morning traffic conditions can only be tested during 07:00-09:00.")
                st.stop()

            if scenario == "peak_evening" and time_block not in [
                "15:00-16:00",
                "16:00-17:00",
                "17:00-18:00",
                "18:00-19:00"
            ]:
                st.error("Please choose a valid time block as peak evening traffic conditions can only be tested during 15:00-19:00.")
                st.stop()

            if scenario == "school_peak" and time_block not in ["07:00-08:00", "15:00-16:00"]:
                st.error("Please choose a valid time block as school peak traffic conditions can only be tested during 07:00-08:00 or 15:00-16:00.")
                st.stop()

            # This calls your existing regression graph function.
            # Keep the function name exactly as yours.
            fig = plot_linear_regression_comparison(
                north,
                south,
                east,
                west,
                scenario,
                change_type,
                direction,
                adaptive
            )

            # Show graph on the right side
            st.pyplot(fig)

        else:
            st.info("Choose analytics settings on the left, then click Run Analytics.")


# =============================
# Scenarios page
# =============================

elif page == "Scenarios":
    # Page title.
    st.title("Traffic Scenarios")

    # Explanation.
    st.write("This page explains the JSON-style scenarios used in the Infrastructure Planner.")

    # Scenario descriptions.
    scenarios = {
        "normal": "Normal traffic condition.",
        "peak_morning": "Morning peak traffic condition.",
        "peak_evening": "Evening peak traffic condition.",
        "school_peak": "School peak traffic condition.",
        "rain": "Rain reduces driving efficiency.",
        "sandstorm": "Sandstorm reduces visibility and slows traffic.",
        "accident": "Accident causes congestion and diversion.",
        "event": "Event traffic increases demand.",
        "construction": "Construction creates delay and reduced road efficiency."
    }

    # Display scenarios.
    for name, description in scenarios.items():
        st.subheader(name)
        st.write(description)