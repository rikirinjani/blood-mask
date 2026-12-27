USE `synthetic`;
CREATE TABLE `a` (`email` varchar(100) COLLATE utf8mb4_general_ci, `note` varchar(50)) ENGINE=InnoDB;
CREATE TABLE `b` (`email` varchar(100) COLLATE utf8mb4_general_ci, `note` varchar(50)) ENGINE=InnoDB;
INSERT INTO `a` VALUES ('anna@example.invalid','keep-a'),('bob@example.invalid','keep-b');
INSERT INTO `b` VALUES ('anna@example.invalid','anna@example.invalid');
