import importlib.util
spec = importlib.util.spec_from_file_location("api", "[Cleaning]Building_Permits_API.py")
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)

