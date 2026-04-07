import os
from pathlib import Path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
import config

SCOPES = ['https://www.googleapis.com/auth/drive.file']

def get_drive_service():
    """Authenticates the user using credentials.json and returns the Drive API service."""
    creds = None
    token_path = config.APP_DATA_DIR / 'token.json'
    credentials_path = config.APP_DATA_DIR / 'credentials.json'

    # The file token.json stores the user's access and refresh tokens
    if token_path.exists():
        try:
            creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
        except Exception:
            pass

    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                # Refresh failed, need to re-auth
                creds = None
        
        if not creds:
             # Check if credentials.json exists
            if not credentials_path.exists():
                raise FileNotFoundError(
                    f"Google Drive credentials not found.\n\n"
                    f"Please create an OAuth Client ID in Google Cloud Console\n"
                    f"and save it as:\n{credentials_path}"
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                str(credentials_path), SCOPES)
            
            # Open browser for authentication
            creds = flow.run_local_server(port=0)
            
        # Save the credentials for the next run
        with open(token_path, 'w') as token:
            token.write(creds.to_json())

    return build('drive', 'v3', credentials=creds)
