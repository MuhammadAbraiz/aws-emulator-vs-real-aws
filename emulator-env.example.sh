# Copy this, edit the two paths, then set EMULATOR_ENV to your copy. Clears real AWS credentials first.
unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN AWS_PROFILE AWS_DEFAULT_PROFILE
EMU_PORT="${EMU_PORT:-9297}"
export EMU_BIN=/path/to/aws-emulator EMU_HOME=/path/to/empty/emulator-home
export EMU_FILES="$EMU_HOME/.aws/emulator/$EMU_PORT" EMULATOR_TELEMETRY=off
export AWS_ENDPOINT_URL="https://127.0.0.1:$EMU_PORT" AWS_REGION=us-west-2 AWS_DEFAULT_REGION=us-west-2
export AWS_CONFIG_FILE="$EMU_FILES/config" AWS_SHARED_CREDENTIALS_FILE="$EMU_FILES/emulator_credentials"
export AWS_EC2_METADATA_DISABLED=true AWS_DISABLE_HOST_PREFIX_INJECTION=true AWS_PAGER=""
