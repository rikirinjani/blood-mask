USE `synthetic`;
CREATE TABLE `t` (`name` varchar(100) COLLATE utf8mb4_bin, `doc` text) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('José Example','{"payload": "{\\"payload\\": \\"{\\\\\\"t\\\\\\":\\\\\\"Jos\\\\\\\\u00e9 Example\\\\\\"}\\"}"}');
