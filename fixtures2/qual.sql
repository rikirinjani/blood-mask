USE `db_a`;
CREATE TABLE `contacts` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `contacts` VALUES (1,'a1@example.test');
USE `db_b`;
CREATE TABLE `contacts` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `contacts` VALUES (1,'b1@example.test');
INSERT INTO `db_a`.`contacts` VALUES (2,'a2@example.test');
USE `db_a`;
INSERT INTO `db_b`.`contacts` VALUES (2,'b2@example.test');
