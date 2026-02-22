#!/bin/bash

# Phase 1 Verification Script
# This script runs all verification steps for Phase 1: Foundation Setup

echo "======================================================================"
echo "🔍 PHASE 1: FOUNDATION SETUP - VERIFICATION"
echo "======================================================================"
echo ""

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Change to serving directory
cd "$(dirname "$0")/.." || exit 1

echo "📍 Working directory: $(pwd)"
echo ""

# Step 1: Check Python environment
echo "======================================================================"
echo "Step 1: Checking Python environment..."
echo "======================================================================"
python3 --version
echo ""

# Step 2: Install dependencies
echo "======================================================================"
echo "Step 2: Installing dependencies..."
echo "======================================================================"
pip install -r requirements.txt
echo ""

# Step 3: Check .env file
echo "======================================================================"
echo "Step 3: Checking .env file..."
echo "======================================================================"
if [ -f .env ]; then
    echo -e "${GREEN}✅ .env file exists${NC}"
else
    echo -e "${RED}❌ .env file not found${NC}"
    echo "Please create .env file from .env.example"
    exit 1
fi
echo ""

# Step 4: Initialize database
echo "======================================================================"
echo "Step 4: Initializing database (PostGIS + tables)..."
echo "======================================================================"
python scripts/init_db.py
if [ $? -eq 0 ]; then
    echo -e "${GREEN}✅ Database initialized successfully${NC}"
else
    echo -e "${RED}❌ Database initialization failed${NC}"
    exit 1
fi
echo ""

# Step 5: Seed test data
echo "======================================================================"
echo "Step 5: Seeding test data..."
echo "======================================================================"
python scripts/seed_data.py
if [ $? -eq 0 ]; then
    echo -e "${GREEN}✅ Test data seeded successfully${NC}"
else
    echo -e "${RED}❌ Test data seeding failed${NC}"
    exit 1
fi
echo ""

# Step 6: Run tests
echo "======================================================================"
echo "Step 6: Running pytest tests..."
echo "======================================================================"
pytest tests/test_core/ -v
if [ $? -eq 0 ]; then
    echo -e "${GREEN}✅ All tests passed${NC}"
else
    echo -e "${RED}❌ Some tests failed${NC}"
    exit 1
fi
echo ""

# Step 7: Test Pydantic models
echo "======================================================================"
echo "Step 7: Testing Pydantic models..."
echo "======================================================================"
python -c "
from app.models.auth import LoginRequest
from app.models.vehicle import VehicleResponse
from app.models.fleet import FleetResponse
print('✅ All Pydantic models imported successfully')
"
if [ $? -eq 0 ]; then
    echo -e "${GREEN}✅ Pydantic models working${NC}"
else
    echo -e "${RED}❌ Pydantic model import failed${NC}"
    exit 1
fi
echo ""

# Final summary
echo "======================================================================"
echo "🎉 PHASE 1 VERIFICATION COMPLETE!"
echo "======================================================================"
echo ""
echo "✅ All checks passed!"
echo ""
echo "📋 Summary:"
echo "   ✓ Dependencies installed"
echo "   ✓ Database initialized (PostGIS enabled)"
echo "   ✓ Tables created"
echo "   ✓ Test data seeded"
echo "   ✓ All tests passed"
echo "   ✓ Pydantic models working"
echo ""
echo "⚠️  IMPORTANT: Delete seed_data.py after testing:"
echo "   rm scripts/seed_data.py"
echo ""
echo "🚀 Next steps:"
echo "   1. Review Phase 2 plan (Data Access Layer)"
echo "   2. Start implementing repositories"
echo ""
echo "======================================================================"

