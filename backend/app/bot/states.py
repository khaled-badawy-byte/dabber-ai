"""FSM states for multi-step conversations."""
from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class SaleFlow(StatesGroup):
    choosing_product = State()
    entering_quantity = State()
    confirming = State()


class ExpenseFlow(StatesGroup):
    entering_amount = State()
    entering_description = State()
    choosing_category = State()


class ImportFlow(StatesGroup):
    waiting_file = State()
    confirming = State()
