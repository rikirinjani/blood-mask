USE `synthetic`;
CREATE TABLE `t` (`name` varchar(100) COLLATE utf8mb4_bin, `doc` text) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('Smith & Budi','{"t":"x"}
{"t":"Smith \\u0026 Budi"}');
