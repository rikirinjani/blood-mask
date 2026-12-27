USE `synthetic`;
CREATE TABLE `t` (`name` varchar(50) COLLATE utf8mb4_general_ci, `code` varchar(50) COLLATE utf8mb4_general_ci, `doc` text) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('Anna','Exampleton','{"\\u0045xampleton":"\\u201cAnna\\u201d"}');
