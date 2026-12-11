# HW-4 часть 1: hadoop + mapreduce

HDFS в докере: namenode + 3 datanode, плюс yarn (resourcemanager + nodemanager), чтобы mapreduce
задачи крутились на настоящем кластере. Образ apache/hadoop:3.5.0.

В config/hdfs-site.xml:
- dfs.replication=3
- dfs.blocksize=16 МБ (с дефолтными 128 МБ файл 220 МБ был бы всего 2 блока)
- сократил heartbeat/recheck интервалы, иначе namenode минут 10 считает упавший datanod живым

## запуск

    ./scripts/01_start.sh    # кластер + datagen (~3 мин)
    ./scripts/02_fsck.sh
    ./scripts/03_job_with_combiner.sh
    ./scripts/04_job_no_combiner.sh
    ./scripts/05_stop_datanode.sh
    ./scripts/06_fsck_degraded.sh
    ./scripts/07_degraded_read_and_job.sh
    ./scripts/08_start_datanode.sh
    ./scripts/09_fsck_recovered.sh
    ./scripts/10_stop.sh

вывод всего пишется в results/.

## данные

datagen (init сервис в compose) генерит /data/events.csv: 221.8 МБ, 4.4 млн строк, сид
зафиксирован. Формат:

    event_id,user_id,type,produced_at,amount
    evt-0000000001,47821,view,2026-09-17T08:31:04,0.00
    evt-0000000002,90142,purchase,2026-10-02T21:47:19,84.10

типы событий распределены неравномерно: view 45%, click 25%, add_to_cart 12%, purchase 15%, refund 3%.
amount логнормальный, для view/click нулевой. Даты за 3 месяца (сентябрь-ноябрь 2026).
~0.05% строк специально поломаны (не хватает поля, мусор в user_id, неизвестный тип, битая дата,
мусорный amount, пустая строка и т.д.), чтобы счетчик битых строк в задаче был не пустой.

## mapreduce

hadoop streaming на питоне. mapper.py проверяет строку (5 полей, user_id число, тип из известных,
дата по формату, amount число) и валидную отдает как "type<TAB>1<TAB>amount". Битые пропускает и
пишет reporter:counter в stderr, streaming это понимает и инкрементит счетчик
HW4-DataQuality / Bad input lines.

reducer.py суммирует count и amount по типам. Вход и выход одинакового формата, поэтому тот же
скрипт подсунут как combiner.

## 1. fsck

results/01_fsck_after_upload.txt. Файл разбился на 14 блоков по 16 МБ (последний ~14.5 МБ),
у каждого Live_repl=3, реплики раскиданы по всем трем датанодам.

![fsck после загрузки](screenshots/01_fsck.png)

## 2. combiner

Счетчики из логов джоб:

                            с combiner   без
    map output records      4397852      4397852
    reduce input records    70           4397852
    reduce shuffle bytes    1764         70244621
    bad input lines         2149         2149

Результат на выходе одинаковый. Map output records не меняется, потому что combiner крутится
уже после mapper'а. С combiner каждый map-таск сворачивает свой выход локально: 14 тасков * 5
типов = 70 записей, и по сети в reduce уходит 1.7 КБ вместо 70 МБ. Без combiner все 4.4 млн
записей едут в reducer целиком, он их сортирует и мержит сам. Итог одинаковый потому что сумма
ассоциативна и коммутативна, частичные суммы все равно складываются в то же самое.

![задача с combiner, counters](screenshots/02_job_with_combiner.png)

![задача без combiner, counters](screenshots/03_job_no_combiner.png)

## 3. отказ datanode

Гипотеза: namenode перестанет получать heartbeat'ы, пометит узел
мертвым, fsck покажет under-replicated, у блоков останется 2 реплики из 3. Чтение и mapreduce
должны продолжить работать, для чтения блока достаточно одной живой реплики. Когда датанод
вернется, namenode сам дореплицирует до 3.

Результат:
- после stop datanode3: live datanodes (2), 22 under-replicated, из них 14 блоков
  events.csv ("Target Replicas is 3 but found 2 live replica(s)"), файл при этом HEALTHY.
  NN заметил смерть и пересчитал реплики за минуты 2-4

![упавший datanode, fsck](screenshots/04_fsck_datanode_down.png)

- чтение файла работает, mapreduce задача тоже отработала, результат тот же

![чтение и задача при упавшем датаноде](screenshots/05_read_job_degraded.png)

- при двух живых датанодах репликацию до 3 восстановить нельзя, третью реплику некуда класть.
  Так и висит under-replicated, пока узел не вернется
- после start datanode3: under replicated blocks 0, average block replication 3.0

![после возвращения датанода](screenshots/06_fsck_recovered.png)

Гипотеза подтвердилась.
