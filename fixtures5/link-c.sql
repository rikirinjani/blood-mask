USE `synthetic`;
CREATE TABLE `t` (`email` varchar(255) COLLATE utf8mb4_general_ci, `backup` varchar(255) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES ('same@example.test','same@example.test'),(NULL,NULL);
