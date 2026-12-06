"""
Решение задачи линейного программирования из раздела 10 отчёта:
распределение бюджета ремонта между номерами категорий «люкс» и «стандарт».

Модель:  max F = 30*x1 + 10*x2
         120*x1 + 50*x2 <= 780   (бюджет, тыс. руб.)
         6*x1 + 4*x2    <= 60    (трудозатраты, чел.-дни)
         x1, x2 >= 0, целые
Метод: полный перебор целочисленных допустимых планов (область мала).
"""

BUDGET = 780      # тыс. руб.
LABOR = 60        # чел.-дней

best_plan = None
best_F = -1
total = 0

for x1 in range(BUDGET // 120 + 1):          # 0..6
    for x2 in range(BUDGET // 50 + 1):       # 0..15
        budget_used = 120 * x1 + 50 * x2
        labor_used = 6 * x1 + 4 * x2
        if budget_used <= BUDGET and labor_used <= LABOR:
            total += 1
            F = 30 * x1 + 10 * x2
            if F > best_F:
                best_F = F
                best_plan = (x1, x2, budget_used, labor_used)

x1, x2, budget_used, labor_used = best_plan
print("Перебор допустимых целочисленных планов завершён.")
print(f"Проверено планов: {total}")
print(f"Оптимальный план: x1 = {x1} (люкс), x2 = {x2} (стандарт)")
print(f"Бюджет: {budget_used} из {BUDGET} тыс. руб.")
print(f"Трудозатраты: {labor_used} из {LABOR} чел.-дней")
print(f"Максимальный прирост выручки: F = {best_F} тыс. руб./мес.")