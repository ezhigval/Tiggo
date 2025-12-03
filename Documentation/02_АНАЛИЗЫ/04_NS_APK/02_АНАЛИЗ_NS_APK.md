# Как работает NS.apk

## 🎯 Назначение приложения

**NS.apk** (Navistart) - это простое приложение-лаунчер, которое позволяет:
1. **Запускать любое Android приложение** по его package name
2. **Запускать приложения на втором дисплее** (для проекции на приборную панель/HUD)
3. **Автоматически запускать приложение** при загрузке системы
4. **Реагировать на системные события** через Broadcast Receiver

---

## 🏗️ Архитектура приложения

### Основные компоненты:

```
NS.apk
├── MainActivity          # UI для настройки и ручного запуска
├── boot (Service)        # Foreground Service для автозапуска
├── GoNavi                # Константы для системных сообщений
├── MyReceiver            # Broadcast Receiver для системных событий
└── SystemMessageReceiver # Receiver для навигационных сообщений
```

---

## 📱 MainActivity - Пользовательский интерфейс

### Что делает:

1. **Отображает UI** с полем ввода package name
2. **Сохраняет настройки** в SharedPreferences
3. **Запускает сервис** для автозапуска
4. **Позволяет вручную запустить** приложение

### Ключевой код:

```java
public class MainActivity extends AppCompatActivity {
    SharedPreferences settings;
    
    @Override
    public void onCreate(Bundle savedInstanceState) {
        // Загружает сохраненный package name (по умолчанию: "ru.yandex.yandexmaps")
        textin.setText(loadText("pkg", this.settings));
        
        // Кнопка запуска на дисплее 1
        button.setOnClickListener(v -> {
            saveText("pkg", textin.getText().toString(), settings);
            staboot(1, getApplicationContext()); // Запуск на дисплее 1
        });
        
        // Кнопка запуска на дисплее 0
        button2.setOnClickListener(v -> {
            saveText("pkg", textin.getText().toString(), settings);
            staboot(0, getApplicationContext()); // Запуск на дисплее 0
        });
    }
}
```

### Механизм запуска приложения:

```java
private void DispMap(View v, int d, String pkg) {
    // 1. Получает список всех дисплеев
    DisplayManager displayManager = (DisplayManager) getSystemService("display");
    Display[] dis = displayManager.getDisplays();
    
    // 2. Проверяет наличие второго дисплея
    if (dis.length > 1) {
        // 3. Получает Intent для запуска приложения
        Intent i = getPackageManager().getLaunchIntentForPackage(pkg);
        
        if (i != null) {
            // 4. Создает опции для запуска на указанном дисплее
            ActivityOptions options = ActivityOptions.makeBasic()
                .setLaunchDisplayId(dis[d].getDisplayId());
            
            // 5. Запускает приложение
            startActivity(i, options.toBundle());
        }
    }
}
```

**Как это работает:**
- `getLaunchIntentForPackage(pkg)` - получает стандартный Intent для запуска приложения
- `ActivityOptions.setLaunchDisplayId()` - указывает на каком дисплее запустить
- `startActivity()` - запускает Activity

---

## 🔄 boot.java - Foreground Service (Автозапуск)

### Что делает:

1. **Работает в фоне** постоянно (Foreground Service)
2. **Автоматически запускает** приложение при старте системы
3. **Слушает Broadcast события** от системы автомобиля
4. **Отправляет системные сообщения** в навигационную систему

### Жизненный цикл:

```java
public class boot extends Service {
    
    @Override
    public void onCreate() {
        // 1. Создает Notification Channel (для Foreground Service)
        NotificationChannel channel = new NotificationChannel(
            "NaviStartService", "Background", 3
        );
        
        // 2. Регистрирует Broadcast Receiver
        this.receiver = new MyReceiver();
        registerReceiver(this.receiver, 
            new IntentFilter("desay.broadcast.map.meter.interaction"));
        
        // 3. Запускает Foreground Service
        startForeground(1, builder.build());
    }
    
    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        // 1. Загружает package name из настроек
        this.settings = getSharedPreferences("pkg", 0);
        String pkg = loadText("pkg", settings); // По умолчанию: "ru.yandex.yandexmaps"
        
        // 2. Отправляет ping в систему
        ping();
        
        // 3. Получает номер дисплея из Intent
        int displayId = intent.getIntExtra("d", -1);
        
        // 4. Запускает приложение на указанном дисплее
        if (displayId > -1) {
            DispMap(null, displayId, pkg);
        }
        
        return START_STICKY; // Сервис перезапускается при падении
    }
}
```

### Ключевые особенности:

1. **Foreground Service:**
   - Работает постоянно в фоне
   - Показывает уведомление (требование Android)
   - Не убивается системой

2. **Broadcast Receiver:**
   ```java
   registerReceiver(receiver, 
       new IntentFilter("desay.broadcast.map.meter.interaction"));
   ```
   - Слушает события от системы автомобиля
   - Может реагировать на команды (например, запуск навигации)

3. **Автозапуск:**
   - При старте системы сервис автоматически запускается
   - Читает package name из SharedPreferences
   - Запускает приложение на указанном дисплее

4. **Системные сообщения:**
   ```java
   void ping() {
       Intent intent = new Intent("turbodog.navigation.system.message");
       intent.putExtra("CODE", 207);
       intent.putExtra("DATA", 0);
       sendBroadcast(intent);
   }
   ```
   - Отправляет сообщения в навигационную систему
   - Код 207 - возможно, сигнал готовности

---

## 📡 GoNavi.java - Системные сообщения

### Назначение:

Содержит константы для отправки навигационных данных в систему автомобиля.

### Формат сообщений:

```java
public class GoNavi {
    // Action для Broadcast Intent
    public static final String SEND_SYSTEM_MESSAGE = "turbodog.navigation.system.message";
    
    // Поля сообщения
    public static final String MESSAGE_CODE = "CODE";
    public static final String MESSAGE_DATA = "DATA";
    public static final String MESSAGE_TURN_TYPE = "TURN_TYPE";      // Тип поворота
    public static final String MESSAGE_TURN_DIST = "TURN_DIST";     // Расстояние до поворота
    public static final String MESSAGE_TURN_TIME = "TURN_TIME";     // Время до поворота
    public static final String MESSAGE_REMAINING_DIST = "REMAINING_DIST"; // Оставшееся расстояние
    public static final String MESSAGE_REMAINING_TIME = "REMAINING_TIME"; // Оставшееся время
    public static final String MESSAGE_ARRIVE_TIME = "ARRIVE_TIME"; // Время прибытия
    public static final String MESSAGE_CURRENT_ROAD = "CURRENT_ROAD"; // Текущая дорога
    public static final String MESSAGE_NEXT_ROAD = "NEXT_ROAD";     // Следующая дорога
}
```

### Пример отправки данных:

```java
// Отправка информации о повороте
Intent intent = new Intent("turbodog.navigation.system.message");
intent.putExtra("CODE", 200);              // Код сообщения
intent.putExtra("TURN_TYPE", 1);            // Тип поворота (1 = направо)
intent.putExtra("TURN_DIST", 500);          // 500 метров до поворота
intent.putExtra("TURN_TIME", 30);           // 30 секунд до поворота
intent.putExtra("REMAINING_DIST", 5000);     // 5 км до цели
intent.putExtra("REMAINING_TIME", 300);      // 5 минут до цели
sendBroadcast(intent);
```

**Важно:** Это формат, который использует TurboDog для отправки данных на приборную панель!

---

## 🔔 MyReceiver - Broadcast Receiver

### Назначение:

Слушает системные события и может реагировать на команды от системы автомобиля.

### Регистрация:

```java
// В boot.java
registerReceiver(this.receiver, 
    new IntentFilter("desay.broadcast.map.meter.interaction"));
```

### Обработка событий:

```java
public class MyReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        Bundle bundle = intent.getExtras();
        if (bundle != null) {
            int map_area = bundle.getInt("map_area");
            
            // map_area = 1: Запустить на дисплее 1 (приборная панель)
            if (map_area == 1) {
                staboot(1, context);
            }
            
            // map_area = 2: Запустить на дисплее 0 (основной экран)
            if (map_area == 2 && this.boot) {
                staboot(0, context);
            }
        }
    }
}
```

**События от системы:**
- `"desay.broadcast.map.meter.interaction"` - команды от системы автомобиля
- `map_area = 1` - запустить навигацию на приборной панели
- `map_area = 2` - запустить навигацию на основном экране
- Система может управлять запуском навигации!

---

## 🔄 Полный цикл работы

### 1. Первый запуск (установка):

```
Пользователь устанавливает NS.apk
    ↓
Открывает MainActivity
    ↓
Вводит package name (например: "ru.yandex.yandexnavi")
    ↓
Нажимает кнопку запуска
    ↓
MainActivity сохраняет package name в SharedPreferences
    ↓
MainActivity запускает boot Service
    ↓
boot Service запускает приложение на указанном дисплее
```

### 2. Автозапуск при загрузке системы:

```
Система загружается
    ↓
boot Service автоматически запускается (RECEIVE_BOOT_COMPLETED)
    ↓
boot.onCreate() - регистрирует Broadcast Receiver
    ↓
boot.onStartCommand() - загружает package name из настроек
    ↓
boot.DispMap() - запускает приложение на указанном дисплее
    ↓
boot.ping() - отправляет сигнал готовности в систему
```

### 3. Реакция на системные события:

```
Система автомобиля отправляет Broadcast
    ↓
Intent: "desay.broadcast.map.meter.interaction"
    Extra: "map_area" = 1 или 2
    ↓
MyReceiver получает событие
    ↓
MyReceiver.onReceive() проверяет map_area:
    - map_area = 1 → запускает навигацию на дисплее 1 (приборная панель)
    - map_area = 2 → запускает навигацию на дисплее 0 (основной экран)
    ↓
Вызывает staboot(displayId, context)
    ↓
boot Service запускает приложение на указанном дисплее
```

**Важно:** Система автомобиля может управлять навигацией через Broadcast Intent!

### 4. Отправка навигационных данных:

```
NS.apk (или другое приложение) хочет отправить данные
    ↓
Создает Intent с action "turbodog.navigation.system.message"
    ↓
Добавляет данные (TURN_TYPE, TURN_DIST, и т.д.)
    ↓
Отправляет через sendBroadcast()
    ↓
Система автомобиля получает данные
    ↓
Отображает на приборной панели/HUD
```

---

## 💡 Ключевые механизмы

### 1. Запуск приложения на втором дисплее

**Проблема:** Как запустить приложение на приборной панели/HUD?

**Решение:**
```java
DisplayManager displayManager = getSystemService("display");
Display[] displays = displayManager.getDisplays();

if (displays.length > 1) {
    Intent intent = getPackageManager().getLaunchIntentForPackage(packageName);
    ActivityOptions options = ActivityOptions.makeBasic()
        .setLaunchDisplayId(displays[1].getDisplayId()); // Второй дисплей
    startActivity(intent, options.toBundle());
}
```

**Как это работает:**
- Android поддерживает несколько дисплеев
- Первый дисплей (0) - основной экран
- Второй дисплей (1) - приборная панель/HUD
- `setLaunchDisplayId()` указывает на какой дисплей запустить

### 2. Автозапуск через Foreground Service

**Проблема:** Как автоматически запускать приложение при загрузке?

**Решение:**
- Использовать Foreground Service
- Зарегистрировать `RECEIVE_BOOT_COMPLETED` в манифесте
- При старте системы сервис автоматически запускается
- Сервис читает настройки и запускает приложение

### 3. Коммуникация с системой через Broadcast

**Проблема:** Как общаться с системой автомобиля?

**Решение:**
- Использовать Broadcast Intent
- Слушать события: `"desay.broadcast.map.meter.interaction"`
- Отправлять данные: `"turbodog.navigation.system.message"`
- Система автомобиля обрабатывает эти события

---

## 🎯 Применение для нашего проекта

### Что мы можем использовать:

1. **Механизм запуска приложений:**
   - Использовать `getLaunchIntentForPackage()` для запуска Яндекс Навигатора
   - Запускать на втором дисплее для проекции

2. **Foreground Service:**
   - Создать Bridge Service на основе boot.java
   - Автозапуск Яндекс Навигатора
   - Мониторинг состояния навигации

3. **Broadcast Intent:**
   - Слушать события от Яндекс Навигатора
   - Отправлять данные в систему через `"turbodog.navigation.system.message"`
   - Интегрироваться с системой автомобиля

4. **Формат навигационных данных:**
   - Использовать формат из GoNavi.java
   - Отправлять TURN_TYPE, TURN_DIST, и т.д.
   - Система уже знает этот формат!

---

## 📝 Выводы

**NS.apk - это простой, но эффективный лаунчер:**

1. ✅ **Простота:** Использует стандартные Android API
2. ✅ **Гибкость:** Может запустить любое приложение
3. ✅ **Интеграция:** Работает с системой автомобиля через Broadcast
4. ✅ **Надежность:** Foreground Service обеспечивает постоянную работу

**Для нашего проекта:**
- Это идеальная основа для Bridge Service
- Механизм запуска уже работает
- Формат коммуникации с системой известен
- Можно расширить функциональность

---

**Дата:** 2024  
**Версия:** 1.0

