-- 5 分钟粒度电压数据（新表，勿动旧的 ads_qos_voltage_trend）
-- 3 条产线 × 今天/昨天 × 00:00~23:55 每 5 分钟 = 1728 行
-- 电压 = 235 基准 + 正弦 + 噪声 + 固定尖峰（12:30~13:10 / 20:00~20:30 超 235，便于验证红色标记）
DROP TABLE IF EXISTS vividime.ads_qos_voltage_5min;
CREATE TABLE vividime.ads_qos_voltage_5min (
  ts              datetime      NOT NULL,
  production_line varchar(32)   NOT NULL,
  voltage         decimal(8,2)  NOT NULL,
  PRIMARY KEY (ts, production_line),
  KEY idx_line_ts (production_line, ts)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT INTO vividime.ads_qos_voltage_5min (ts, production_line, voltage)
SELECT
  TIMESTAMP(DATE_SUB(CURDATE(), INTERVAL d.dy DAY)) + INTERVAL (n.num * 5) MINUTE AS ts,
  l.name AS production_line,
  ROUND(
    235
    + 8.0 * SIN(2 * PI() * (n.num * 5) / 1440 + l.phase)
    + 2.5 * SIN(2 * PI() * (n.num * 5) / 95 + l.phase)
    + (RAND() - 0.5) * 2.4
    + CASE WHEN n.num BETWEEN 150 AND 158 THEN 9
           WHEN n.num BETWEEN 240 AND 246 THEN 7
           ELSE 0 END,
    2) AS voltage
FROM (SELECT 0 AS dy UNION ALL SELECT 1) d
JOIN (
  SELECT a.n + 10 * b.n + 100 * c.n AS num
  FROM (SELECT 0 n UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4
        UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9) a
  CROSS JOIN (SELECT 0 n UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4
        UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9) b
  CROSS JOIN (SELECT 0 n UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4
        UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9) c
) n ON n.num < 288
CROSS JOIN (
  SELECT '电控一线' AS name, 0.0 AS phase
  UNION ALL SELECT '电控二线', 1.1
  UNION ALL SELECT '电控三线', 2.2
) l
ORDER BY ts, l.name;
