from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    MONGODB_URI: str = "mongodb://localhost:27017"
    MONGODB_DB: str = "shrimpwatch"

    DD_API_KEY: str = ""
    DD_APP_KEY: str = ""
    DD_SITE: str = "datadoghq.com"
    DD_ENV: str = "development"
    DD_SERVICE: str = "shrimpwatch"
    # Dashboard id (from its URL or `python -m app.cli.datadog_push`): the incident panel links straight to it
    DD_DASHBOARD_ID: str = ""
    # Farmer alert: comma-separated addresses datadog_push adds to notify:email monitors (kept in .env only)
    FARMER_ALERT_EMAILS: str = ""
    # Where the farmer opens the control panel from the alert (a URL their phone can reach); empty = no link
    PUBLIC_BASE_URL: str = ""
    # Shared secret the Datadog auto-remediation workflow sends in X-Automation-Token; empty = automation disabled.
    # Kept in .env only; datadog_push writes it into the workflow's request header.
    AUTOMATION_TOKEN: str = ""
    # Datadog RUM for the control panel (Digital Experience -> RUM Applications); both empty = no RUM.
    # The client token is public by design (it only sends browser events), the application id is not a secret.
    DD_RUM_APPLICATION_ID: str = ""
    DD_RUM_CLIENT_TOKEN: str = ""

    DD_AGENT_HOST: str = "localhost"
    DD_TRACE_AGENT_PORT: int = 8126
    DD_DOGSTATSD_PORT: int = 8125

    FARM_ID: str = "farm-001"
    FARM_NAME: str = "ShrimpWatch Demo Farm"
    NUM_PONDS: int = 6
    # Times shown as text (the Datadog incident table) are in the farm's local time; stored times stay naive UTC
    FARM_TIMEZONE: str = "Asia/Ho_Chi_Minh"

    SIMULATOR_INTERVAL_SEC: int = 30
    API_URL: str = "http://localhost:8000"

    TS_TTL_SECONDS: int = 7 * 24 * 3600
    ROLLUP_TTL_SECONDS: int = 365 * 24 * 3600
    ROLLUP_INTERVAL_SEC: int = 300

    TEMP_WARN_LOW: float = 26.0
    TEMP_WARN_HIGH: float = 32.0
    DO_WARN: float = 4.0
    DO_CRITICAL: float = 3.0
    PH_WARN_LOW: float = 7.5
    PH_WARN_HIGH: float = 8.5
    ALK_WARN: float = 120.0
    CO2_WARN: float = 10.0
    DO_DROP_RATE_WARN_MGPERL_PER_MIN: float = 0.05
    # The ponds run at about 15 ppt: a swing of more than 5 ppt either way (rain; drought or salt intrusion) is a shock
    SALINITY_WARN_LOW: float = 10.0
    SALINITY_WARN_HIGH: float = 20.0
    ORP_WARN_LOW: float = 100.0
    NH3_WARN: float = 0.1
    NITRITE_WARN: float = 1.0
    TAN_WARN: float = 1.0  # below the ~1.45 mg/L juvenile safe level (Zhang et al. 2019), above lab larvae/PL limits
    PH_SWING_WARN: float = 0.5
    # Warn when the straight-line DO forecast reaches DO_CRITICAL within this many minutes
    DO_FORECAST_WARN_MIN: float = 30.0

    # Worker: check interval and thresholds for detecting pump failure / recovery
    WORKER_INTERVAL_SEC: int = 30
    DO_WINDOW_SEC: int = 300
    # The level rules (temperature, pH, salinity and aerator power averages, lowest DO) read this many of the latest
    # readings: at one reading per 30 s an incident opens and recovers a minute or two after the water changes.
    # Counted in readings, not seconds, so a late reading never looks like a recovered pond. The DO drop rate keeps
    # the whole DO_WINDOW_SEC: over one minute its slope would be sensor noise
    LEVEL_READINGS: int = 2
    PUMP_FAILED_MAX_WATTS: float = 50.0
    PUMP_RUNNING_MIN_WATTS: float = 500.0
    # Consecutive pump_status = 0 readings that mean the aerator has stopped (checked at ingest and by the worker)
    PUMP_STOPPED_READINGS: int = 2
    DO_RECOVERY_MARGIN: float = 0.5
    # Detection SLO: a critical incident opens within this many seconds of the fault
    DETECTION_SLO_SEC: int = 120
    # How far back an injected fault (aerator failure, condition, scenario) can explain a new incident
    FAULT_LOOKBACK_SEC: int = 2 * 3600
    # A remedy that has not moved the root-cause metric towards normal after this many seconds has failed
    REMEDY_CHECK_SEC: int = 60
    # Sensor feed per pond: a water-quality probe silent for this long is offline, one that delivered fewer than
    # this share of its expected readings over the window is flaky (the simulator sends one every 30 s)
    SENSOR_WINDOW_SEC: int = 300
    SENSOR_STEP_SEC: int = 30
    SENSOR_STALE_SEC: int = 120
    SENSOR_MIN_COMPLETENESS: float = 0.5


settings = Settings()
