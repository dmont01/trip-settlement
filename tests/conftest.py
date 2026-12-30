import os

# Tests never read the private data, even if this terminal was used to show it.
os.environ["TRIP_DATA"] = "demo"
