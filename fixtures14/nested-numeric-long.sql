USE `synthetic`;
CREATE TABLE `t` (`name` varchar(50) COLLATE utf8mb4_general_ci, `code` varchar(50) COLLATE utf8mb4_general_ci, `doc` json) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('Anna','12345678','{"a":[[123,12345678]]}');
