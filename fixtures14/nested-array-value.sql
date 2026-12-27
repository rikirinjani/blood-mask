USE `synthetic`;
CREATE TABLE `t` (`name` varchar(50) COLLATE utf8mb4_general_ci, `doc` longtext CHECK (json_valid(`doc`))) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('Anna','{"a":[[1,2],["x","\\u0041nna"]]}');
