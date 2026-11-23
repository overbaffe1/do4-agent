# Обезличенные примеры

`questions.example.json` и `plan.example.json` — вымышленные данные для проверки интерфейса и не относятся к реальному тесту. Посмотреть проверку без доступа к Moodle:

```bash
python -m do4_agent check-plan examples/questions.example.json examples/plan.example.json
```

Она проверит формат и напечатает оставшееся время (считается от изменения примера). Она не подтверждает научную правильность и ничего не отправляет.
