USE `synthetic`;
CREATE TABLE `t` (`name` varchar(50) COLLATE utf8mb4_general_ci, `code` varchar(50) COLLATE utf8mb4_general_ci, `doc` longtext CHECK (json_valid(`doc`))) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('Anna','Exampleton','{"\\u0041nna":"\\u0045xampleton"}');
