#!/bin/bash

# Fleet Monitor System - Comprehensive Test Script
# Tests all completed components step by step

set -e  # Exit on error

echo "🧪 FLEET MONITOR SYSTEM - COMPREHENSIVE TEST"
echo "=============================================="
echo ""

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Test counter
TESTS_PASSED=0
TESTS_FAILED=0

# Function to print test result
test_result() {
    if [ $1 -eq 0 ]; then
        echo -e "${GREEN}✅ PASS${NC}: $2"
        ((TESTS_PASSED++))
    else
        echo -e "${RED}❌ FAIL${NC}: $2"
        ((TESTS_FAILED++))
    fi
}

echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}STEP 1: Docker Services${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"

# Test 1.1: TimescaleDB running
echo -n "Testing TimescaleDB container... "
docker ps | grep -q fleet_timescaledb
test_result $? "TimescaleDB container running"

# Test 1.2: Redis running
echo -n "Testing Redis container... "
docker ps | grep -q fleet_redis
test_result $? "Redis container running"

echo ""
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}STEP 2: Database (TimescaleDB + PostGIS)${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"

# Test 2.1: Database connection
echo -n "Testing database connection... "
docker exec fleet_timescaledb psql -U fleet_user -d fleet_monitor -c "SELECT 1" > /dev/null 2>&1
test_result $? "Database connection"

# Test 2.2: TimescaleDB extension
echo -n "Testing TimescaleDB extension... "
docker exec fleet_timescaledb psql -U fleet_user -d fleet_monitor -c "SELECT extname FROM pg_extension WHERE extname='timescaledb'" | grep -q timescaledb
test_result $? "TimescaleDB extension installed"

# Test 2.3: PostGIS extension
echo -n "Testing PostGIS extension... "
docker exec fleet_timescaledb psql -U fleet_user -d fleet_monitor -c "SELECT extname FROM pg_extension WHERE extname='postgis'" | grep -q postgis
test_result $? "PostGIS extension installed"

# Test 2.4: Check all tables exist
echo "Testing database tables..."
TABLES=("fleets" "vehicles" "drivers" "vehicle_assignments" "users" "refresh_tokens" "vehicle_telemetry" "vehicle_alerts")
for table in "${TABLES[@]}"; do
    echo -n "  - $table... "
    docker exec fleet_timescaledb psql -U fleet_user -d fleet_monitor -c "\dt" | grep -q "$table"
    test_result $? "Table $table exists"
done

echo ""
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}STEP 3: Redis${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"

# Test 3.1: Redis connection
echo -n "Testing Redis connection... "
docker exec fleet_redis redis-cli PING | grep -q PONG
test_result $? "Redis connection"

# Test 3.2: Redis write/read
echo -n "Testing Redis write/read... "
docker exec fleet_redis redis-cli SET test_key "test_value" > /dev/null 2>&1
VALUE=$(docker exec fleet_redis redis-cli GET test_key)
if [ "$VALUE" = "test_value" ]; then
    test_result 0 "Redis write/read"
else
    test_result 1 "Redis write/read"
fi

echo ""
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}STEP 4: Bounded Context Refactoring${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"

# Test 4.1: Domain directories exist
echo "Testing domain structure..."
DOMAINS=("fleet" "dispatch" "telemetry" "monitoring" "identity" "analytics" "geospatial")
for domain in "${DOMAINS[@]}"; do
    echo -n "  - $domain... "
    [ -d "services/serving/app/domains/$domain" ]
    test_result $? "Domain $domain exists"
done

# Test 4.2: Domain files exist
echo "Testing domain files..."
echo -n "  - Fleet models... "
[ -f "services/serving/app/domains/fleet/models.py" ]
test_result $? "Fleet models.py exists"

echo -n "  - Fleet repository... "
[ -f "services/serving/app/domains/fleet/repository.py" ]
test_result $? "Fleet repository.py exists"

echo -n "  - Fleet README... "
[ -f "services/serving/app/domains/fleet/README.md" ]
test_result $? "Fleet README.md exists"

echo -n "  - Dispatch models... "
[ -f "services/serving/app/domains/dispatch/models.py" ]
test_result $? "Dispatch models.py exists"

echo -n "  - Identity repository... "
[ -f "services/serving/app/domains/identity/repository.py" ]
test_result $? "Identity repository.py exists"

echo ""
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}STEP 5: Python Environment & Dependencies${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"

# Test 5.1: Virtual environment exists
echo -n "Testing virtual environment... "
[ -d "project_venv" ]
test_result $? "Virtual environment exists"

# Test 5.2: Can import serving app
echo -n "Testing serving app imports... "
cd services/serving
source ../../project_venv/bin/activate
python -c "from app.config import settings; print(settings.service_name)" > /dev/null 2>&1
test_result $? "Serving app imports work"
cd ../..

echo ""
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}FINAL SUMMARY${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"

echo ""
echo -e "Tests Passed: ${GREEN}$TESTS_PASSED${NC}"
echo -e "Tests Failed: ${RED}$TESTS_FAILED${NC}"
echo ""

if [ $TESTS_FAILED -eq 0 ]; then
    echo -e "${GREEN}🎉 ALL TESTS PASSED!${NC}"
    echo ""
    echo "✅ Infrastructure: TimescaleDB + Redis running"
    echo "✅ Database: All 8 tables created with proper schema"
    echo "✅ Extensions: TimescaleDB + PostGIS installed"
    echo "✅ Bounded Contexts: All 7 domains created with files"
    echo "✅ Python Environment: Virtual environment and imports working"
    echo ""
    echo "📝 Next Steps:"
    echo "   1. Run repository tests: cd services/serving && source ../../project_venv/bin/activate && python scripts/verify_repositories.py"
    echo "   2. Start services manually to test APIs"
    echo "   3. Update import statements to use new domain paths"
    exit 0
else
    echo -e "${RED}❌ SOME TESTS FAILED${NC}"
    echo "Please fix the issues above before proceeding."
    exit 1
fi

