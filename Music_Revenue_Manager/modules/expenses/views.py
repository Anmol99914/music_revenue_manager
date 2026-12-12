from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render

from modules.artists.views import _ctx, _membership, _require_delete, _require_write
from .forms import ExpenseForm
from .models import Expense
from .services import create_expense, delete_expense, update_expense

# Create your views here.

@login_required
def expense_list(request, slug):
    m = _membership(request, slug)
    expenses = Expense.objects.filter(workspace=m.workspace).select_related("release")
    total = expenses.aggregate(t=Sum("amount"))["t"] or 0
    return render(request, "expenses/expense_list.html",
                  _ctx(request, m, expenses=expenses, total=total, active="expenses"))


@login_required
def expense_create(request, slug):
    m = _membership(request, slug)
    _require_write(m)
    form = ExpenseForm(request.POST or None, workspace=m.workspace)
    if request.method == "POST" and form.is_valid():
        create_expense(workspace=m.workspace, user=request.user, **form.cleaned_data)
        messages.success(request, "Expense recorded.")
        return redirect("expense_list", slug=slug)
    return render(request, "expenses/expense_form.html",
                  _ctx(request, m, form=form, title="Add expense", active="expenses"))


@login_required
def expense_update(request, slug, pk):
    m = _membership(request, slug)
    _require_write(m)
    expense = get_object_or_404(Expense, pk=pk, workspace=m.workspace)
    form = ExpenseForm(request.POST or None, instance=expense, workspace=m.workspace)
    if request.method == "POST" and form.is_valid():
        update_expense(expense=expense, **form.cleaned_data)
        messages.success(request, "Expense updated.")
        return redirect("expense_list", slug=slug)
    return render(request, "expenses/expense_form.html",
                  _ctx(request, m, form=form, title="Edit expense", active="expenses"))


@login_required
def expense_delete(request, slug, pk):
    m = _membership(request, slug)
    _require_delete(m)
    expense = get_object_or_404(Expense, pk=pk, workspace=m.workspace)
    if request.method == "POST":
        delete_expense(expense=expense)
        messages.success(request, "Expense deleted.")
        return redirect("expense_list", slug=slug)
    return render(request, "expenses/expense_confirm_delete.html",
                  _ctx(request, m, expense=expense, active="expenses"))